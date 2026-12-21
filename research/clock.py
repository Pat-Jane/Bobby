#!/usr/bin/env python3
"""How does the engine spend its clock, and what would another plan have bought?

A match needs thousands of games to tell two time plans apart. This tool plays a few dozen, writes
down how long every move took compared to its plan, and replays them with changed formulas. The
result is the average number of doublings of the search effort per move. Near 20,000 nodes per move
a doubling is worth roughly 100 Elo, and less the longer the games are.

    python research/clock.py record 1+0.01 --engine bobby --games 48
    python research/clock.py replay 1+0.01
    python research/clock.py replay 1+0.01 --optimum 1024,1536,2048 --horizon 15,25

Without options the replay shows the plan in src/adaptive.h. Every option takes a list of values.
The clock is counted in nodes, 1,000 to the millisecond, so other programs on the machine do not
matter. The recordings are in work/clock. A replay cannot know what a longer search would have
found, so a plan that looks good here still has to win games.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import pathlib
import re
import sys
import threading

import lab
import spsa

FOLDER = lab.WORK / "clock"
OVERHEAD = 10  # the default of the option Move Overhead, in ms


def parse(tc: str) -> tuple[float, float, int]:
    """10+0.1, 10+0 or 40/10 as base time and increment in ms, and moves per period."""
    moves, _, clock = tc.rpartition("/")
    base, _, inc = clock.partition("+")
    return float(base) * 1000, float(inc or 0) * 1000, int(moves or 0)


def record(a: argparse.Namespace) -> None:
    base, inc, period = parse(a.tc)
    fens = lab.opening_file("screen")[0].read_text(encoding="utf-8").splitlines()
    games: list = []

    def play(fen: str, engines: list) -> list:
        """One game; for every move: ply, clock before it in ms, time used in ms, moves to the time control."""
        field = fen.split()
        first = (int(field[5]) - 1) * 2 + (field[1] == "b") if len(field) > 5 else 0
        clock, log, moves, losing, level = [float(base)] * 2, [[], []], [], [0, 0], 0
        for e in engines:
            e.new_game()
        while len(moves) < 300:
            side = len(moves) & 1
            e = engines[side]
            e.send(f"position fen {fen}" + (" moves " + " ".join(moves) if moves else ""))
            togo = period - len(moves) // 2 % period if period else 0
            if period and togo == period and len(moves) > 1:
                clock[side] += base
            e.send(f"go wtime {base:.0f} btime {base:.0f} winc {inc:.0f} binc {inc:.0f}" + f" movestogo {togo}" * bool(period))
            best, info = e.read("bestmove")
            move = best.split()[1]
            if move == "(none)":
                break
            # a search that was cut off ends with a bound, and only that line has all its nodes
            nodes, score = re.search(r" nodes (\d+)", e.last), re.search(r" score (cp|mate) (-?\d+)", info)
            used = int(nodes[1]) / spsa.NODES_PER_MS if nodes else 0.0
            cp = 0 if not score else int(score[2]) if score[1] == "cp" else 30000 * (1 if int(score[2]) > 0 else -1)
            log[side].append([first + len(moves), round(clock[side], 2), used, togo])
            clock[side] += inc - used
            moves.append(move)
            losing[side] = losing[side] + 1 if cp <= -600 else 0
            level = level + 1 if abs(cp) <= 20 else 0
            if losing[side] >= 3 or (len(moves) >= 68 and level >= 16):
                break
        return log

    def work(k: int) -> None:
        engines = [spsa.Engine(a.engine), spsa.Engine(a.engine)]
        for e in engines:
            e.set({"nodestime": spsa.NODES_PER_MS, "Adaptive Search": "true" if a.options else "false"})
            e.set(dict(o.split("=") for o in filter(None, a.options.split(","))))
        for g in range(k, a.games, a.workers):
            games.append(play(fens[(a.offset + g) % len(fens)], engines))
        for e in engines:
            e.close()

    threads = [threading.Thread(target=work, args=(k,)) for k in range(a.workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    FOLDER.mkdir(parents=True, exist_ok=True)
    data = json.dumps({"base": base, "inc": inc, "period": period, "engine": lab.engine_info(a.engine), "games": games})
    if not a.options:
        file(a.tc).write_text(data)
    show_clock(games)
    print(f"{len(games)} games, {sum(len(s) for g in games for s in g)} moves")


def show_clock(games: list) -> None:
    """The clock as it really ran: time per move by ten moves, and what was left."""
    sides = [s for g in games for s in g if s]
    steps = [[m[2] for s in sides for m in s[i:i + 10]] for i in range(0, 60, 10)]
    left = [s[-1][1] - s[-1][2] for s in sides]
    print("ms per move, by ten moves: " + " ".join(f"{sum(x) / len(x):.1f}" for x in steps if x))
    print(f"lowest clock {min(m[1] - m[2] for s in sides for m in s):.0f} ms, final clock {sum(left) / len(left):.0f} ms")


def file(tc: str) -> pathlib.Path:
    return FOLDER / (tc.replace("/", "in") + ".json")


def current(name: str) -> int:
    """The value of a time management parameter in the working tree, the shallow one if there are two."""
    text = (lab.ROOT / "src" / "adaptive.h").read_text(encoding="utf-8")
    return int(re.search(rf"X\({name}, (-?\d+),", text)[1])


def fade(plan: float, inc: float) -> float:
    """The weight of the factors, as in Adaptive::Budget: 1 up to 12 ms per move and 0 from 120 ms on,
    and less if the increment is below half of the plan."""
    plan = max(plan, 1.0)
    return min(1.0, 2 * inc / plan) * min(1.0, max(0.0, math.log(120 / plan) / math.log(120 / 12)))


def plan(clock: float, inc: float, ply: int, togo: int, adjust: float | None, change: dict) -> tuple[float, float, float | None]:
    """Planned and longest time for a move in ms, computed as in timeman.cpp."""
    horizon = min(togo, 50) if togo else 50 if clock >= 1000 else max(int(clock * 0.05), change.get("horizon", 0))
    # the lag is measured from the second move on
    lag = change.get("lag", OVERHEAD) if adjust is not None or ply > change.get("first", 0) else OVERHEAD
    left = max(1.0, clock + inc * (horizon - 1) - lag * (2 + horizon))
    if togo:
        share, limit = min((0.88 + ply / 116.4) / horizon, 0.88 * clock / left), 1.3 + 0.11 * horizon
    else:
        if adjust is None:
            adjust = 0.3272 * math.log10(left) - 0.4141
        log = math.log10(max(clock, 1) / 1000)
        share = min(0.012112 + (ply + 3.22713) ** 0.46866 * min(0.0029869 + 0.00033554 * log, 0.004905), 0.19404 * clock / left) * adjust
        limit = min(6.873, max(3.3744 + 3.0608 * log, 3.1441) + ply / 12.352)
    w = 0.0 if togo else fade(share * left, inc) if change.get("fade", True) else 1.0
    share *= 1 + (change.get("optimum", 1024) / 1024 - 1) * w
    limit *= 1 + (change.get("maximum", 1024) / 1024 - 1) * w
    best = max(1.0, share * left)
    hard = 0.8097 * clock - OVERHEAD
    if change.get("reserve"):
        hard = min(hard, clock - OVERHEAD - change["reserve"])
        best = min(best, max(1.0, hard))
    return best, max(best, min(hard, limit * best)), adjust


def replay(data: dict, change: dict) -> tuple[float, float, float, list[float]]:
    """Doublings bought by a plan, the lowest clock, the mean final clock, and the time per move in steps of ten moves."""
    won = total = 0.0
    lowest, final = float("inf"), []
    used, count = [0.0] * 6, [0] * 6
    for side in (s for g in data["games"] for s in g):
        clock, then, now, last = float(data["base"]), None, None, 0
        for i, (ply, before, spent, *rest) in enumerate(side):
            togo = rest[0] if rest else 0
            if togo > last > 0:
                clock += data["base"]
            last = togo
            old, _, then = plan(before, data["inc"], ply, togo, then, {})
            new, limit, now = plan(clock, data["inc"], ply, togo, now, {**change, "first": side[0][0]})
            t = min(max(spent / old * new, 0.3), limit)
            weight = max(0.5, 1 - i / 60)  # upstream's own plan at 10+0.1 values early moves about this much more
            won, total = won + weight * math.log2(t / max(spent, 0.3)), total + weight
            clock += data["inc"] - t
            lowest = min(lowest, clock)
            used[min(5, i // 10)] += t
            count[min(5, i // 10)] += 1
        final.append(clock)
    return won / total, lowest, sum(final) / len(final), [u / max(1, c) for u, c in zip(used, count)]


def show(a: argparse.Namespace) -> None:
    data = json.loads(file(a.tc).read_text())
    if data["period"]:
        sys.exit("Games with periods keep upstream's plan, there is nothing to compare.")
    names = ("optimum", "maximum", "horizon", "reserve", "lag")
    now = {"lag": 1 if current("tmLag") else OVERHEAD,
           **{n: current("tm" + n.capitalize()) for n in names[:4]}}
    lists = [[int(x) for x in getattr(a, n).split(",")] if getattr(a, n) else [now[n]] for n in names]
    print(f"{len(data['games'])} games at {a.tc}, compared with upstream's plan\n"
          " optimum maximum horizon reserve lag  doublings  lowest clock  final clock  ms per move, by ten moves")
    for row in [(1024, 1024, 0, 0, OVERHEAD), *itertools.product(*lists)]:
        change = dict(zip(names, row), fade=a.fade)
        change["reserve"] = min(change["reserve"], 0.09 * data["base"])
        won, lowest, final, used = replay(data, change)
        print("{:8d} {:7d} {:7d} {:7d} {:3d} ".format(*row) + f"{won:+10.3f} {lowest:10.0f} ms {final:9.0f} ms  "
              + " ".join(f"{u:6.1f}" for u in used))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(required=True)
    q = sub.add_parser("record", help="play games with upstream's time plan and write down the clock")
    q.add_argument("tc")
    q.add_argument("--engine", default="bobby")
    q.add_argument("--games", type=int, default=48)
    q.add_argument("--workers", type=int, default=5)
    q.add_argument("--offset", type=int, default=0)
    q.add_argument("--options", default="", help="play with these engine options instead, and only show the clock")
    q.set_defaults(f=record)
    q = sub.add_parser("replay", help="replay the recorded games with other plans")
    q.add_argument("tc")
    q.add_argument("--optimum", help="factor on the planned time, 1024 = 1")
    q.add_argument("--maximum", help="factor on the longest time, 1024 = 1")
    q.add_argument("--horizon", help="least number of moves to plan ahead")
    q.add_argument("--reserve", help="ms that stay on the clock")
    q.add_argument("--lag", help="ms that a move is expected to lose, upstream 10")
    q.add_argument("--no-fade", dest="fade", action="store_false", help="apply the factors at any time per move")
    q.set_defaults(f=show)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
