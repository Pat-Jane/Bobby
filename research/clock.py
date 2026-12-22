#!/usr/bin/env python3
"""How does the engine spend its clock, and what would another plan have bought?

A match needs thousands of games to tell two time plans apart. This tool plays a few dozen, writes
down how long every move took compared to its plan, and replays them with changed formulas. The
result is the average number of doublings of the search effort per move. Near 20,000 nodes per move
a doubling is worth roughly 100 Elo, and less the longer the games are.

    python research/clock.py record 1+0.01 --engine bobby --games 48
    python research/clock.py replay 1+0.01
    python research/clock.py replay 1+0.01 --optimum 1024,1536,2048 --horizon 15,25
    python research/clock.py replay 5+0 --at 60+0 --real-lag 2 --duel

Without options the replay shows the plan in src/adaptive.h. Every option takes a list of values.
With --at the games are replayed at another time control than the one they were recorded at. With
--duel the plan plays against upstream's in the same game, and both see both clocks, as on a real
clock: whoever is behind takes less time. Otherwise each plan has the clock to itself.
Doublings are averaged twice, since it is not known for sure what a move is worth: once with early
moves counting for more, and once with all moves counting the same. phases.py can tell more.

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
        engines = [spsa.Engine(a.engine, a.hash), spsa.Engine(a.engine, a.hash)]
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


def plan(clock: float, inc: float, ply: int, togo: int, adjust: float | None, change: dict,
         real_lag: float = 0.0, other: float | None = None) -> tuple[float, float, float | None]:
    """Planned and longest time for a move in ms, computed as in timeman.cpp. `change` has the values of
    Bobby's plan and is empty for upstream's, `other` is the clock of the opponent if the engine knows it."""
    horizon = min(togo, 50) if togo else 50
    # Bobby's plan needs an increment, and applies in full from half a percent of the clock on
    refill = min(200 * inc / max(clock, 1), 1.0) if change and change.get("refill", True) else 1.0
    if not togo and clock < 1000:
        horizon = max(int(clock * 0.05), int(change.get("horizon", 0) * refill))
    # the lag is measured from the second move on
    lag = change.get("lag", OVERHEAD)
    lag = OVERHEAD + (lag + real_lag - OVERHEAD) * refill if lag < OVERHEAD and ply > change.get("first", 0) else OVERHEAD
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
    if other is not None and togo != 1:
        share *= 1 + 0.9 * (1 - w if change else 1) * min((clock - other) / (1 + clock + other), 0)
    best = max(1.0, share * left)
    hard = 0.8097 * clock - max(OVERHEAD, real_lag)
    if change.get("reserve") and refill > 0:
        hard = min(hard, clock - max(OVERHEAD, real_lag) - change["reserve"] * refill)
        best = min(best, max(1.0, hard))
    return best, max(best, min(hard, limit * best)), adjust


def use(planned: float) -> float:
    """Time that a move takes on average, as a factor of its plan in ms. Longer searches settle on a move
    sooner and stop earlier. Fitted to 44,000 moves with upstream's plan, between 1+0 and 60+0, where it
    falls from 2.7 to 0.9 and hardly depends on the number of the move."""
    return 0.6 + 2.29 * (1 + planned / 12.2) ** -0.43


def patterns(data: dict) -> list[list[tuple[int, float, int]]]:
    """For every side of every game its moves: ply, time used compared with what is usual for such a plan,
    moves to the time control."""
    sides = []
    for side in (s for g in data["games"] for s in g if s):
        adjust, moves = None, []
        for ply, before, spent, *rest in side:
            togo = rest[0] if rest else 0
            planned, _, adjust = plan(before, data["inc"], ply, togo, adjust, {})
            moves.append((ply, spent / planned / use(planned), togo))
        sides.append(moves)
    return sides


class Side:
    """The clock of one side in a replayed game."""

    def __init__(self, moves: list, base: float, inc: float, change: dict, real_lag: float):
        self.moves, self.base, self.inc, self.real_lag = moves, base, inc, real_lag
        self.change = {**change, "first": moves[0][0]} if change else {}
        self.clock, self.adjust, self.togo, self.used, self.shown = base, None, 0, [], []

    def move(self, other: float | None = None) -> bool:
        """Play the next move. False if there is none, or if the clock ran out."""
        if len(self.used) == len(self.moves) or self.clock <= 0:
            return False
        ply, factor, togo = self.moves[len(self.used)]
        if togo > self.togo > 0:
            self.clock += self.base
        self.togo = togo
        planned, limit, self.adjust = plan(self.clock, self.inc, ply, togo, self.adjust, self.change, self.real_lag, other)
        self.used.append(max(min(factor * use(planned) * planned, limit), 0.3))
        self.clock -= self.used[-1] + self.real_lag
        self.shown.append(self.clock)
        if self.clock > 0:
            self.clock += self.inc
        return self.clock > 0


def replay(sides: list, base: float, inc: float, change: dict, real_lag: float = 0.0, duel: bool = False) -> dict:
    """What a plan buys, compared with upstream's."""
    won, total = [0.0, 0.0], [0.0, 0.0]
    used, count, lost, lowest, final = [0.0] * 8, [0] * 8, 0, float("inf"), 0.0
    for n, moves in enumerate(sides):
        new = Side(moves, base, inc, change, real_lag)
        old = Side(sides[n ^ 1] if duel else moves, base, inc, {}, real_lag)
        if duel:  # the sides of one game are next to each other in the list
            order = (new, old) if new.moves[0][0] < old.moves[0][0] else (old, new)
            while order[0].move(order[1].clock) and order[1].move(order[0].clock):
                pass
        else:
            while new.move():
                pass
            while old.move():
                pass
        for i, (x, y) in enumerate(zip(old.used, new.used)):
            # upstream's own plan at 10+0.1 values early moves about this much more than late ones
            for k, weight in enumerate((max(0.5, 1 - i / 60), 1.0)):
                won[k] += weight * math.log2(y / x)
                total[k] += weight
        for i, t in enumerate(new.used):
            used[min(7, i // 10)] += t
            count[min(7, i // 10)] += 1
        lost += new.shown[-1] <= 0
        lowest, final = min(lowest, *new.shown), final + max(0.0, new.shown[-1])
    return {"early": won[0] / total[0], "even": won[1] / total[1], "lowest": max(0.0, lowest), "final": final / len(sides),
            "lost": lost, "used": [u / max(1, c) for u, c in zip(used, count)]}


def show(a: argparse.Namespace) -> None:
    data = json.loads(file(a.tc).read_text())
    if data["period"]:
        sys.exit("Games with periods keep upstream's plan, there is nothing to compare.")
    base, inc, _ = parse(a.at or a.tc)
    names = ("optimum", "maximum", "horizon", "reserve", "lag")
    now = {"lag": 1 if current("tmLag") else OVERHEAD,
           **{n: current("tm" + n.capitalize()) for n in names if n != "lag"}}
    lists = [[int(x) for x in getattr(a, n).split(",")] if getattr(a, n) else [now[n]] for n in names]
    sides = patterns(data)
    print(f"{len(sides) // 2} games recorded at {a.tc}, replayed at {a.at or a.tc}"
          + f" with {a.real_lag:g} ms lost per move" * bool(a.real_lag) + ", " + ("against" if a.duel else "compared with")
          + " upstream's plan\n"
          " optimum maximum horizon reserve lag   doublings, early/even  out of time  lowest   final  ms per move, by ten moves")
    upstream = (1024, 1024, 0, 0, OVERHEAD)
    for row in [upstream, *itertools.product(*lists)]:
        change = dict(zip(names, row), fade=a.fade, refill=a.refill) if row != upstream else {}
        if change:
            change["reserve"] = min(change["reserve"], 0.09 * base)
        r = replay(sides, base, inc, change, a.real_lag, a.duel)
        print("{:8d} {:7d} {:7d} {:7d} {:3d} ".format(*row) + f"{r['early']:+12.3f} {r['even']:+10.3f} {r['lost']:12d} "
              f"{r['lowest']:7.0f} {r['final']:7.0f}  " + " ".join(f"{u:6.1f}" for u in r["used"]))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(required=True)
    q = sub.add_parser("record", help="play games with upstream's time plan and write down the clock")
    q.add_argument("tc")
    q.add_argument("--engine", default="bobby")
    q.add_argument("--games", type=int, default=48)
    q.add_argument("--workers", type=int, default=5)
    q.add_argument("--offset", type=int, default=0)
    q.add_argument("--hash", type=int, default=16)
    q.add_argument("--options", default="", help="play with these engine options instead, and only show the clock")
    q.set_defaults(f=record)
    q = sub.add_parser("replay", help="replay the recorded games with other plans")
    q.add_argument("tc")
    q.add_argument("--optimum", help="factor on the planned time, 1024 = 1")
    q.add_argument("--maximum", help="factor on the longest time, 1024 = 1")
    q.add_argument("--horizon", help="least number of moves to plan ahead")
    q.add_argument("--reserve", help="ms that stay on the clock")
    q.add_argument("--lag", help="ms that a move is expected to lose on top of the measured lag, or 10 for upstream's fixed overhead")
    q.add_argument("--at", help="replay at this time control instead, for example 60+0")
    q.add_argument("--real-lag", type=float, default=0.0, help="ms that every move really loses")
    q.add_argument("--duel", action="store_true", help="play against upstream's plan, with both clocks known to both")
    q.add_argument("--no-fade", dest="fade", action="store_false", help="apply the factors at any time per move")
    q.add_argument("--no-refill", dest="refill", action="store_false", help="apply the plan without an increment as well")
    q.set_defaults(f=show)
    a = p.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
