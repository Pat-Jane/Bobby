#!/usr/bin/env python3
"""Tune the shallow column of src/adaptive.h by simultaneous perturbation (SPSA).

Each worker keeps two engine processes alive, picks a random direction, plays one
colour-reversed game pair between theta+ and theta- at a fixed number of nodes per move and
moves theta towards the winner. Fixed nodes make the result independent of whatever else
the machine is doing. Progress is saved continuously; running the same command resumes.

    python research/lab.py  build bobby-tune --define=-DBOBBY_TUNE
    python research/spsa.py run  T1 --nodes 12000 --pairs 15000
    python research/spsa.py show T1            # current values, ready for adaptive.h

Before tuning, `screen` measures many discrete changes at once. In every pair each feature is
switched on for one randomly chosen side and off for the other, so all games inform every
feature and the cost does not grow with the number of ideas:

    python research/spsa.py screen S1 --pairs 6000 --features research/features/S1.txt
    python research/spsa.py effects S1
"""
from __future__ import annotations

import argparse
import math
import pathlib
import queue
import random
import re
import subprocess
import threading
import time
from collections.abc import Callable

import lab
from board import Board

TUNING = lab.ROOT / "research" / "tuning"


class Engine:
    """A UCI engine process driven synchronously."""

    def __init__(self, name: str, hash_mb: int = 16):
        self.p = subprocess.Popen([str(lab.ENGINES / (name + lab.EXE))], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                  bufsize=1 << 16, encoding="utf-8", **lab.IDLE_PRIORITY)
        self.state: dict[str, str] = {}
        self.last = ""  # the last info line with a score, bounds included
        self.score: int | None = None  # of its last search in this game, in centipawns
        self.send("uci")
        self.read("uciok")
        self.set({"Hash": hash_mb, "Threads": 1})

    def send(self, line: str) -> None:
        self.p.stdin.write(line + "\n")

    def read(self, prefix: str) -> tuple[str, str]:
        """Read up to the line starting with prefix; also return the last scored info line."""
        self.p.stdin.flush()
        info = ""
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("engine process ended unexpectedly")
            if line.startswith(prefix):
                return line, info
            if " score " in line:
                self.last = line
                if "bound" not in line:
                    info = line

    def set(self, options: dict) -> None:
        for k, v in options.items():
            if self.state.get(k) != str(v):
                self.send(f"setoption name {k} value {v}")
                self.state[k] = str(v)

    def new_game(self) -> None:
        self.score = None
        self.send("ucinewgame")
        self.send("isready")
        self.read("readyok")

    def go(self, position: str, limit: int | tuple[int, int], clocks: tuple[float, float] | None = None) -> tuple[str, int]:
        self.last = ""
        self.send(position)
        if isinstance(limit, int):
            self.send(f"go nodes {limit}")
        else:  # the engine keeps its own clock in nodes, so its own time is only read once per game
            base, inc = limit
            white, black = clocks or (base, base)
            self.send(f"go wtime {max(white, 1):.0f} btime {max(black, 1):.0f} winc {inc} binc {inc}")
        best, info = self.read("bestmove")
        m = re.search(r" score (cp|mate) (-?\d+)", info)
        cp = 0
        if m:
            v = int(m.group(2))
            cp = v if m.group(1) == "cp" else (30000 if v > 0 else -30000)
        self.score = cp
        return best.split()[1], cp

    def close(self) -> None:
        try:
            self.send("quit")
            self.p.stdin.flush()
            self.p.wait(5)
        except Exception:
            self.p.kill()


NODES_PER_MS = 1000


def parse_limit(t: dict) -> int | tuple[int, int]:
    """A node count, or a clock such as 1+0.01 as (base, increment) in milliseconds.

    Clocks run in nodes, at NODES_PER_MS, through the engine's `nodestime` option. Time
    management can then be tuned on a busy machine: a slow core only makes the game last longer.
    """
    if not t.get("clock"):
        return t["nodes"]
    base, inc = t["clock"].split("+")
    return round(float(base) * 1000), round(float(inc) * 1000)


def limit_text(t: dict) -> str:
    return f"{t['clock']} at {t.get('nodes_per_ms', NODES_PER_MS)} nodes per ms" if t.get("clock") else f"{t['nodes']} nodes"


def per_ms_field(a: argparse.Namespace) -> dict[str, int]:
    return {"nodes_per_ms": a.per_ms} if a.per_ms != NODES_PER_MS else {}


def new_engine(t: dict) -> Engine:
    e = Engine(t["engine"]["name"])
    if t.get("clock"):
        e.set({"nodestime": t.get("nodes_per_ms", NODES_PER_MS)})
    e.set(t.get("options") or {})
    return e


def duel(x: dict, fens: list[str], workers: int) -> dict:
    """Colour-reversed pairs between two engines with a clock counted in nodes, for lab.py."""
    limit, per_ms = parse_limit({"clock": x["limit"]}), x.get("nodes_per_ms", NODES_PER_MS)
    todo, lock, errors = list(enumerate(fens)), threading.Lock(), []
    penta, wld, games, issues = [0] * 5, [0] * 3, [], {}

    def worker() -> None:
        sides = [Engine(x[k]["name"], x["hash"]) for k in ("candidate", "reference")]
        for e, k in zip(sides, ("options_candidate", "options_reference")):
            e.set({"nodestime": per_ms, "Threads": x["threads"],
                   "UCI_Chess960": "true" if x.get("variant") == "fischerandom" else "false", **(x.get(k) or {})})
        try:
            while True:
                with lock:
                    if not todo or errors:
                        return
                    _, fen = todo.pop(0)
                played = []
                for flip in (0, 1):
                    moves: list[str] = []
                    late: list[int] = []
                    s = play_game(sides[flip], sides[1 - flip], fen, limit, moves, x.get("both_clocks", False), late,
                                  nodes_per_ms=per_ms)
                    played.append((1 - s if flip else s, flip, moves))
                    for side in late:
                        with lock:
                            who = issues.setdefault("time", {"candidate": 0, "reference": 0})
                            who["candidate" if side == flip else "reference"] += 1
                with lock:
                    penta[round(2 * sum(p[0] for p in played))] += 1
                    for s, flip, moves in played:
                        wld[0 if s == 1 else 1 if s == 0 else 2] += 1
                        games.append({"fen": fen, "candidate_first": not flip, "score": s, "moves": " ".join(moves)})
        except Exception as e:  # noqa: BLE001 - raised again below
            errors.append(e)
        finally:
            for e in sides:
                e.close()

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(workers)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    if errors:
        raise errors[0]
    return {"penta": penta, "wld": wld, "issues": issues, "games": games}


def play_game(first: Engine, second: Engine, fen: str, limit: int | tuple[int, int] | Callable | list, moves: list[str] | None = None,
              both_clocks: bool = False, late: list[int] | None = None, times: list[float] | None = None,
              nodes_per_ms: int = NODES_PER_MS) -> float:
    """Play one game and return the score of `first`, who moves first. `moves` receives the game, and
    `times` how long every move took, in ms. With `both_clocks` each engine is told what is left on both
    clocks. A side that has used more of a clock in nodes than it had loses, and `late` receives its
    number, 0 for `first`. The limit can also be a function of the engine and the number of its move,
    from 1 on, that returns nodes, or a list with a limit for each engine.

    A game ends by the rules of chess, or earlier by Fishtest's adjudication: a loss after three own
    moves at or below -600, a draw after move 34 when eight consecutive moves by each side stay
    within 20 centipawns.
    """
    board = Board(fen)
    first.new_game()
    second.new_game()
    moves = [] if moves is None else moves
    bad = [0, 0]
    quiet = 0
    limits = limit if isinstance(limit, list) else [limit, limit]
    clock = [float(x[0]) if isinstance(x, tuple) else math.inf for x in limits]
    white = 0 if board.white else 1  # the engine that plays White
    while len(moves) < 400:
        side = len(moves) & 1
        eng, now = (first, second)[side], limits[side]
        if callable(now):
            now = now(eng, len(moves) // 2 + 1)
        best, cp = eng.go(f"position fen {fen}" + (" moves " + " ".join(moves) if moves else ""), now,
                          (clock[white], clock[1 - white]) if both_clocks else None)
        nodes = re.search(r" nodes (\d+)", eng.last)
        used = int(nodes[1]) / nodes_per_ms if nodes else 0
        if times is not None:
            times.append(used)
        if isinstance(now, tuple):
            clock[side] -= used
            if clock[side] < 0:
                if late is not None:
                    late.append(side)
                return float(side)
            clock[side] += now[1]
        if best == "(none)":  # mated or stalemated
            return 0.5 if cp > -30000 else float(side)
        moves.append(best)
        board.push(best)
        if board.drawn():
            return 0.5
        bad[side] = bad[side] + 1 if cp <= -600 else 0
        if bad[side] >= 3:
            return float(side)
        quiet = quiet + 1 if abs(cp) <= 20 else 0
        if len(moves) >= 68 and quiet >= 16:
            return 0.5
    return 0.5


def parse_params() -> dict[str, dict]:
    text = (lab.ROOT / "src" / "adaptive.h").read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r"X\((\w+), (-?\d+), (-?\d+), (-?\d+), (-?\d+)\)", text):
        n, *v = m.groups()
        shallow, deep, lo, hi = map(int, v)
        out[n] = {"value": float(shallow), "start": shallow, "deep": deep, "min": lo, "max": hi,
                  "c": (hi - lo) / 14}
    return out


ALPHA, GAMMA = 0.602, 0.101


def run(a: argparse.Namespace) -> None:
    path = TUNING / f"{a.id}.json"
    if path.exists():
        t = lab.load_json(path)
        print(f"resuming {a.id} at pair {t['k']} of {t['pairs']}")
    else:
        info = parse_params()
        names = [n for n in a.params.split(",") if n] or list(info)
        for item in filter(None, a.start.split(",")):
            n, v = item.split("=")
            info[n]["value"] = info[n]["start"] = float(v)
        t = {"id": a.id, "kind": "spsa", "title": a.title, "engine": lab.engine_info(a.engine), "nodes": a.nodes, "clock": a.clock, **per_ms_field(a), "pairs": a.pairs, "rate": a.rate,
             "book": "screen", "opening_offset": a.offset, "k": 0, "seconds": 0.0, "created": lab.now(),
             "outcomes": [0] * 5, "hardware": lab.hardware(), "params": {n: info[n] for n in names}}
    lines, limit = lab.opening_file(t["book"])[0].read_text(encoding="utf-8").splitlines(), parse_limit(t)
    per_ms = t.get("nodes_per_ms", NODES_PER_MS)
    lock, stop, errors = threading.Lock(), threading.Event(), queue.Queue()
    n_total, stable = t["pairs"], 0.1 * t["pairs"]
    started = t["k"]
    t0 = time.time()

    def worker(seed: int) -> None:
        rng = random.Random(f"{t['id']}-{started}-{seed}")
        plus, minus = new_engine(t), new_engine(t)
        try:
            while not stop.is_set():
                with lock:
                    if t["k"] >= n_total:
                        return
                    k = t["k"] = t["k"] + 1
                    scale = (n_total / k) ** GAMMA
                    flip, up, down = {}, {}, {}
                    for n, p in t["params"].items():
                        flip[n] = rng.choice((-1, 1))
                        for target, sign in ((up, 1), (down, -1)):
                            v = p["value"] + sign * flip[n] * p["c"] * scale
                            v = min(max(v, p["min"]), p["max"])
                            # Stochastic rounding keeps the gradient alive for small integers.
                            target[f"shallow_{n}"] = math.floor(v + rng.random())
                plus.set(up)
                minus.set(down)
                fen = lines[(t["opening_offset"] + k) % len(lines)]
                s = play_game(plus, minus, fen, limit, nodes_per_ms=per_ms) + 1 - play_game(minus, plus, fen, limit, nodes_per_ms=per_ms)
                with lock:
                    t["outcomes"][round(2 * s)] += 1
                    # step = a_k / c_k * (wins - losses), written relative to the final step sizes
                    step = t["rate"] * ((stable + n_total) / (stable + k)) ** ALPHA / scale
                    for n, p in t["params"].items():
                        p["value"] = min(max(p["value"] + step * p["c"] * 2 * (s - 1) * flip[n], p["min"]), p["max"])
        except Exception as e:  # noqa: BLE001 - reported by the main thread
            errors.put(e)
            stop.set()
        finally:
            plus.close()
            minus.close()

    def save() -> None:
        with lock:
            t["seconds"] = round(t["seconds"] + time.time() - save.t, 1)
            save.t = time.time()
            t["updated"] = lab.now()
            lab.save_json(path, t)

    save.t = t0
    threads = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(a.workers)]
    for th in threads:
        th.start()
    shown = time.time()
    try:
        while any(th.is_alive() for th in threads):
            time.sleep(1)
            if time.time() - save.t > 20:
                save()
            if time.time() - shown > 300:
                shown = time.time()
                report(t, (t["k"] - started) / (time.time() - t0) * 7200)
            if a.minutes and (time.time() - t0) / 60 > a.minutes:
                stop.set()
    except KeyboardInterrupt:
        stop.set()
    for th in threads:
        th.join(60)
    save()
    report(t, (t["k"] - started) / max(1.0, time.time() - t0) * 7200)
    if not errors.empty():
        raise errors.get()


def report(t: dict, speed: float) -> None:
    moved = sorted(t["params"].items(), key=lambda q: -abs(q[1]["value"] - q[1]["deep"]) / q[1]["c"])
    print(f"{t['k']}/{t['pairs']} pairs, {speed:.0f} games/h: "
          + "  ".join(f"{n} {p['deep']}>{p['value']:.0f}" for n, p in moved[:12]), flush=True)


def show(a: argparse.Namespace) -> None:
    t = lab.load_json(TUNING / f"{a.id}.json")
    print(f"{t['id']}: {t['k']} of {t['pairs']} pairs at {limit_text(t)}, outcomes {t['outcomes']}")
    for n, p in t["params"].items():
        d = (p["value"] - p["deep"]) / p["c"]
        print(f"  {n:14s} upstream {p['deep']:6d}  start {p['start']:8.1f}  now {p['value']:8.1f}  "
              f"shift {d:+.2f} c  {'#' * min(30, round(abs(d) * 6))}")
    print(",".join(f"shallow_{n}={round(p['value'])}" for n, p in t["params"].items()))


def apply(a: argparse.Namespace) -> None:
    """Write tuned values into the shallow column of src/adaptive.h."""
    t = lab.load_json(TUNING / f"{a.id}.json")
    f = lab.ROOT / "src" / "adaptive.h"
    text = f.read_text(encoding="utf-8")
    for n, p in t["params"].items():
        text, c = re.subn(rf"X\({n}, -?\d+, ", f"X({n}, {round(p['value'])}, ", text)
        assert c == 1, n
    f.write_text(text, encoding="utf-8", newline="\n")
    print(f"applied {len(t['params'])} values from {t['id']}")


def read_features(path: str) -> dict[str, dict[str, int | str]]:
    """Lines of `name: parameter=value parameter+=change parameter-=change  # note`.

    Changes, kept as signed text, add up when several features move the same parameter.
    """
    out = {}
    for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line:
            name, rest = line.split(":")
            out[name.strip()] = {k: int(v) if not s else s + v for k, s, v in
                                 (re.fullmatch(r"(\w+)([+-]?)=(-?[\d.]+)", q).groups() for q in rest.split())}
    return out


def combine(base: dict, features: list[dict], ranges: dict) -> dict[str, int]:
    """The base with some features applied, inside the range of every option."""
    values = dict(base)
    for f in features:
        values.update({k: v for k, v in f.items() if not isinstance(v, str)})
    for f in features:
        for k, v in f.items():
            if isinstance(v, str):
                values[k] += float(v)
    return {k: min(max(round(v), ranges[k][0]), ranges[k][1]) for k, v in values.items()}


def options(name: str) -> dict[str, tuple[int, int, int]]:
    """Default, lowest and highest value of every tuning option of an engine."""
    out = subprocess.run([str(lab.ENGINES / (name + lab.EXE))], input="uci\nquit\n", capture_output=True, text=True).stdout
    return {m[1]: (int(m[2]), int(m[3]), int(m[4])) for m in
            re.finditer(r"option name shallow_(\w+) type spin default (-?\d+) min (-?\d+) max (-?\d+)", out)}


def screen(a: argparse.Namespace) -> None:
    path = TUNING / f"{a.id}.json"
    if path.exists():
        t = lab.load_json(path)
        print(f"resuming {a.id} at pair {len(t['results'])}")
        t["pairs"] = max(t["pairs"], a.pairs)
    else:
        known = options(a.engine)
        base = {n: p[0] for n, p in known.items()}
        base.update({k: int(v) for k, v in (q.split("=") for q in filter(None, a.start.split(",")))})
        features = read_features(a.features)
        for f in features.values():
            assert set(f) <= set(known), set(f) - set(known)
        if a.centre:
            for f in features.values():
                for k, v in f.items():
                    if isinstance(v, str):
                        base[k] -= float(v) / 2
        t = {"id": a.id, "kind": "screen", "title": a.title, "engine": lab.engine_info(a.engine), "nodes": a.nodes, "clock": a.clock, **per_ms_field(a), "pairs": a.pairs,
             "book": "screen", "opening_offset": a.offset, "created": lab.now(), "hardware": lab.hardware(),
             "base": base, "features": features, "results": []}
    lines, limit = lab.opening_file(t["book"])[0].read_text(encoding="utf-8").splitlines(), parse_limit(t)
    per_ms = t.get("nodes_per_ms", NODES_PER_MS)
    names, base = list(t["features"]), t["base"]
    ranges = {n: p[1:] for n, p in options(t["engine"]["name"]).items()}
    lock, stop, errors = threading.Lock(), threading.Event(), queue.Queue()
    started, t0 = len(t["results"]), time.time()
    counter = [started]

    def worker(seed: int) -> None:
        rng = random.Random(f"{t['id']}-{started}-{seed}")
        first, second = new_engine(t), new_engine(t)
        try:
            while not stop.is_set():
                with lock:
                    k = counter[0]
                    counter[0] += 1
                if k >= t["pairs"]:
                    return
                mask = rng.getrandbits(len(names))
                for engine, on in ((first, mask), (second, ~mask)):
                    values = combine(base, [t["features"][n] for i, n in enumerate(names) if on >> i & 1], ranges)
                    engine.set({f"shallow_{n}": v for n, v in values.items()})
                fen = lines[(t["opening_offset"] + k) % len(lines)]
                s = play_game(first, second, fen, limit, nodes_per_ms=per_ms) + 1 - play_game(second, first, fen, limit, nodes_per_ms=per_ms)
                with lock:
                    t["results"].append([mask, round(2 * s)])
        except Exception as e:  # noqa: BLE001 - reported by the main thread
            errors.put(e)
            stop.set()
        finally:
            first.close()
            second.close()

    threads = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(a.workers)]
    for th in threads:
        th.start()
    saved = time.time()
    try:
        while any(th.is_alive() for th in threads):
            time.sleep(1)
            if a.minutes and (time.time() - t0) / 60 > a.minutes:
                stop.set()
            if time.time() - saved > 30:
                saved = time.time()
                with lock:
                    t["updated"] = lab.now()
                    lab.save_json(path, t)
    except KeyboardInterrupt:
        stop.set()
    for th in threads:
        th.join(60)
    lab.save_json(path, t)
    print(f"{(len(t['results']) - started) / max(1, time.time() - t0) * 7200:.0f} games/h")
    effects(a)
    if not errors.empty():
        raise errors.get()


def feature_effects(t: dict) -> tuple[list[tuple[float, str]], float]:
    """Elo of every feature, on against off, and the common 95% error."""
    r, n = t["results"], len(t["results"])
    var = sum((q / 2 - 1) ** 2 for _, q in r) / n
    rows = [(695 / 2 * sum((1 if m >> i & 1 else -1) * (q / 2 - 1) for m, q in r) / n, name)
            for i, name in enumerate(t["features"])]
    return rows, 1.96 * 695 / 2 * math.sqrt(var / n)


def effects(a: argparse.Namespace) -> None:
    """Estimate what each feature is worth, in Elo, from a screening run."""
    t = lab.load_json(TUNING / f"{a.id}.json")
    n = len(t["results"])
    rows, error = feature_effects(t)
    print(f"{t['id']}: {n} pairs at {limit_text(t)}, every effect +/- {error:.1f} Elo (95%)")
    for e, name in sorted(rows, reverse=True):
        change = t["features"][name]
        text = " ".join(f"{k} {t['base'][k]}>{v}" if not isinstance(v, str) else f"{k} {t['base'][k]}{v}" for k, v in change.items())
        print(f"  {e:+6.1f}  {'*' if abs(e) > error else ' '} {name:12s} {text if len(change) < 7 else f'{len(change)} constants'}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("id")
    r.add_argument("--title", default="", help="short question for the experiment tables")
    r.add_argument("--engine", default="bobby-tune")
    r.add_argument("--nodes", type=int, default=12000)
    r.add_argument("--clock", default="", help="a time control such as 1+0.01 instead of --nodes")
    r.add_argument("--per-ms", type=int, default=NODES_PER_MS, help="nodes per ms of the clock; fewer make a miniature")
    r.add_argument("--pairs", type=int, default=15000)
    r.add_argument("--rate", type=float, default=0.0025, help="final step as a fraction of c per point won")
    r.add_argument("--params", default="", help="comma separated; default is every parameter")
    r.add_argument("--start", default="", help="name=value,... to start away from the current values")
    r.add_argument("--offset", type=int, default=100_000)
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--minutes", type=float)
    c = sub.add_parser("screen")
    c.add_argument("id")
    c.add_argument("--features", default="", help="file with one feature per line; not needed to resume")
    c.add_argument("--title", default="", help="short question for the experiment tables")
    c.add_argument("--engine", default="bobby-tune")
    c.add_argument("--nodes", type=int, default=12000)
    c.add_argument("--clock", default="", help="a time control such as 1+0.01 instead of --nodes")
    c.add_argument("--per-ms", type=int, default=NODES_PER_MS, help="nodes per ms of the clock; fewer make a miniature")
    c.add_argument("--pairs", type=int, default=6000)
    c.add_argument("--start", default="", help="name=value,... to change the common base")
    c.add_argument("--centre", action="store_true", help="take half a step back in every relative change first, so that the "
                                                         "screen measures slopes at the present values, not steps away from them")
    c.add_argument("--offset", type=int, default=150_000)
    c.add_argument("--workers", type=int, default=5)
    c.add_argument("--minutes", type=float)
    for name in ("show", "apply", "effects"):
        sub.add_parser(name).add_argument("id")
    a = ap.parse_args()
    {"run": run, "show": show, "apply": apply, "screen": screen, "effects": effects}[a.cmd](a)


if __name__ == "__main__":
    main()
