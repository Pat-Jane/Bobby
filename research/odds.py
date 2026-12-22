#!/usr/bin/env python3
"""Does more time win as much as worth.py says?

worth.py measures what doubling the time of a move gains, at a fixed number of nodes per move. This tool
checks that in games with real time management. Two engines play, each with a clock of its own, and the
time of every move is written down. Times and values together say how the match should end, and the
games say how it ended.

    python research/odds.py run O1 sf-dev 1.3+0.013 sf-dev 1+0.01 --pairs 600 --offset 345000
    python research/odds.py run O2 sf-dev 1+0.01 sf-dev as:O1 --pairs 400 --offset 346000
    python research/odds.py show O1

Instead of a clock, as:O1 gives every move a fixed time: the average that the second engine of O1 used
for the move with the same number. Clocks count nodes, 1,000 to the millisecond. With --per-ms 100 a game at
10+0.1 is as short as one at 1+0.01 while the engines plan as if it were ten times as long.

Progress is saved in work/clock/, and the same command continues an interrupted run. The summary goes to
research/tuning/.
"""
from __future__ import annotations

import argparse
import json
import math
import threading
import time

import lab
import spsa
import worth

FOLDER = lab.WORK / "clock"
VALUES = "W1"


def limit(text: str) -> tuple[int, int] | list[float]:
    """1+0.01 as base and increment in ms, or as:ID as the ms for every move."""
    if text.startswith("as:"):
        games = [g for pair in lab.load_json(FOLDER / f"{text[3:]}.json").values() for g in pair]
        out: list[float] = []
        for i in range(200):
            used = [g["ms"][1][i] for g in games if len(g["ms"][1]) > i]
            out.append(sum(used) / len(used) if len(used) >= 20 else out[-1])
        return out
    base, inc = text.split("+")
    return round(float(base) * 1000), round(float(inc) * 1000)


def run(a: argparse.Namespace) -> None:
    raw = FOLDER / f"{a.id}.json"
    pairs: dict[str, list] = lab.load_json(raw) if raw.exists() else {}
    lines = lab.opening_file(a.book)[0].read_text(encoding="utf-8").splitlines()
    fens = [lines[(a.offset + k) % len(lines)] for k in range(a.pairs)]
    todo, lock, errors = [f for f in fens if f not in pairs], threading.Lock(), []
    names, limits = (a.first, a.second), [limit(a.first_limit), limit(a.second_limit)]
    # a fixed time is a number of nodes
    limits = [(lambda e, move, x=x: round(x[min(move, len(x)) - 1] * a.per_ms)) if isinstance(x, list) else x for x in limits]
    options = [dict(o.split("=") for o in x) for x in (a.opt, a.opt_second)]

    def work() -> None:
        engines = [spsa.Engine(n, a.hash) for n in names]
        for e, x, o in zip(engines, limits, options):
            e.set({"nodestime": 0 if callable(x) else a.per_ms, **o})
        try:
            while True:
                with lock:
                    if not todo or errors:
                        return
                    fen = todo.pop(0)
                pair = []
                for flip in (0, 1):
                    moves, times, late = [], [], []
                    s = spsa.play_game(engines[flip], engines[1 - flip], fen, [limits[flip], limits[1 - flip]], moves,
                                       a.both_clocks, late, times, a.per_ms)
                    times = [round(t, 2) for t in times]
                    pair.append({"score": 1 - s if flip else s, "late": bool(late), "moves": " ".join(moves),
                                 "ms": [times[flip::2], times[1 - flip::2]]})
                with lock:
                    pairs[fen] = pair
        except Exception as e:  # noqa: BLE001 - raised again below
            errors.append(e)
        finally:
            for e in engines:
                e.close()

    def save() -> None:
        with lock:
            FOLDER.mkdir(parents=True, exist_ok=True)
            raw.write_text(json.dumps(pairs), encoding="utf-8")

    threads = [threading.Thread(target=work, daemon=True) for _ in range(a.workers)]
    for t in threads:
        t.start()
    saved = time.time()
    while any(t.is_alive() for t in threads):
        time.sleep(0.5)
        if time.time() - saved > 60:
            saved = time.time()
            save()
    save()
    if errors:
        raise errors[0]
    t = {"id": a.id, "kind": "odds", "title": a.title, "engines": [lab.engine_info(n) for n in names],
         "options": options, "limits": [a.first_limit, a.second_limit], "nodes_per_ms": a.per_ms,
         "both_clocks": a.both_clocks, "hash": a.hash, "book": a.book, "opening_offset": a.offset,
         "created": lab.now(), "hardware": lab.hardware(), **summary(list(pairs.values()))}
    lab.save_json(spsa.TUNING / f"{a.id}.json", t)
    show(t)


def summary(pairs: list[list[dict]]) -> dict:
    """Result, times by stage of the game, and the result that the times and the values predict."""
    rows = worth.worth(lab.load_json(spsa.TUNING / f"{VALUES}.json"))
    starts = [w["from"] for w in rows]
    ms, count, doublings = [[0.0] * len(rows) for _ in range(2)], [0] * len(rows), [0.0] * len(rows)
    penta, gain, games = [0] * 5, 0.0, [g for p in pairs for g in p]
    for p in pairs:
        penta[round(2 * sum(g["score"] for g in p))] += 1
    for g in games:
        for i, (x, y) in enumerate(zip(*g["ms"])):
            k = worth.stage(i + 1, starts)
            ratio = math.log2(max(x, 0.3) / max(y, 0.3))
            count[k] += 1
            ms[0][k] += x
            ms[1][k] += y
            doublings[k] += ratio
            gain += rows[k]["each"] / 100 * ratio
    average = lambda xs: [round(x / max(1, n), 3) for x, n in zip(xs, count)]
    s = lab.penta_stats(penta)
    return {"pairs": len(pairs), "penta": penta, "wld": [sum(g["score"] == x for g in games) for x in (1, 0, 0.5)],
            "late": sum(g["late"] for g in games), "elo": round(s["elo"], 2), "ci95": round(s["ci95"], 2),
            "stages": starts, "ms": [average(ms[0]), average(ms[1])], "doublings": average(doublings),
            "values": VALUES, "predicted": round(lab.elo_from_score(0.5 + gain / len(games)), 2)}


def show(t: dict) -> None:
    a, b = (f"{e['name']} {x}" + "".join(f" {k}={v}" for k, v in o.items()) for e, x, o in zip(t["engines"], t["limits"], t["options"]))
    print(f"{t['id']}: {a} against {b}, {2 * t['pairs']} games")
    print(f"  {t['elo']:+.1f} +/- {t['ci95']:.1f} Elo, pairs {t['penta']}, lost on time: {t['late']}")
    print(f"  {t['predicted']:+.1f} Elo expected from the times and the values of {t['values']}")
    print("  from move      " + "".join(f"{x:8d}" for x in t["stages"]))
    for name, row in zip(("ms, first", "ms, second"), t["ms"]):
        print(f"  {name:15s}" + "".join(f"{x:8.1f}" for x in row))
    print("  doublings      " + "".join(f"{x:+8.2f}" for x in t["doublings"]))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    for name in ("id", "first", "first_limit", "second", "second_limit"):
        r.add_argument(name)
    r.add_argument("--title", default="", help="short question for the experiment tables")
    r.add_argument("--pairs", type=int, default=500)
    r.add_argument("--book", default="screen")
    r.add_argument("--offset", type=int, default=0, help="first opening to use")
    r.add_argument("--opt", action="append", default=[], help="NAME=VALUE for the first engine")
    r.add_argument("--opt-second", action="append", default=[], help="NAME=VALUE for the second engine")
    r.add_argument("--per-ms", type=int, default=spsa.NODES_PER_MS, help="nodes that count as a millisecond")
    r.add_argument("--both-clocks", action="store_true", help="tell each engine what the other has left")
    r.add_argument("--hash", type=int, default=16)
    r.add_argument("--workers", type=int, default=5)
    sub.add_parser("show").add_argument("id")
    a = p.parse_args()
    if a.cmd == "run":
        run(a)
    else:
        show(lab.load_json(spsa.TUNING / f"{a.id}.json"))


if __name__ == "__main__":
    main()
