#!/usr/bin/env python3
"""Do move ordering tables that start with experience beat tables that start empty?

Before a game, Stockfish fills its history tables with one constant each. Most of the entries are
still untouched when a short search ends. This tool averages the tables over many games of the
engine against itself, and measures how many nodes a search needs with such starting values.

    git apply research/patches/H2-prior.patch
    python research/lab.py build bobby-prior --define=-DBOBBY_TUNE
    python research/prior.py collect --engine bobby-prior --games 600
    python research/prior.py make start.bin --strength 1 --kappa 4
    python research/prior.py measure --engine bobby-prior start.bin

Needs numpy. The files are in work/prior.
"""
from __future__ import annotations

import argparse
import math
import re
import statistics
import threading

import numpy as np

import lab
import spsa

DIR = lab.WORK / "prior"
SHAPES = {"main": (2, 65536), "capture": (16, 64, 2, 8), "pawn": (16, 64),
          "cont": (2, 2, 16, 64, 16, 64), "corr": (16, 64, 16, 64)}
FILL = {"main": -5, "capture": -731, "pawn": -1292, "cont": -553, "corr": 5}
LIMIT = {"main": 7183, "capture": 10692, "pawn": 8192, "cont": 30000, "corr": 1024}
SIZE = sum(math.prod(s) for s in SHAPES.values())


def split(flat: np.ndarray) -> dict[str, np.ndarray]:
    out, at = {}, 0
    for name, shape in SHAPES.items():
        n = math.prod(shape)
        out[name] = flat[at:at + n].reshape(shape)
        at += n
    return out


def mirror(name: str, a: np.ndarray) -> np.ndarray:
    """The same table seen by the other colour: pieces change sides, squares are flipped."""
    pc, sq = np.arange(16) ^ 8, np.arange(64) ^ 56
    if name == "main":
        return a[::-1][:, np.arange(65536) ^ (56 << 6 | 56)]
    if name in ("capture", "pawn"):
        return a[pc][:, sq]
    if name == "cont":
        return a[:, :, pc][:, :, :, sq][:, :, :, :, pc][:, :, :, :, :, sq]
    return a[pc][:, sq][:, :, pc][:, :, :, sq]


def go(e: spsa.Engine, position: str, limit: str) -> tuple[str, int, int]:
    e.send(position)
    e.send("go " + limit)
    best, info = e.read("bestmove")
    m = re.search(r" score (cp|mate) (-?\d+)", info)
    cp = 0 if not m else int(m[2]) if m[1] == "cp" else 30000 if int(m[2]) > 0 else -30000
    n = re.search(r" nodes (\d+)", info)
    return best.split()[1], cp, int(n[1]) if n else 0


def self_play(e: spsa.Engine, fen: str, nodes: int, each=None, plies: int = 200) -> list[str]:
    e.new_game()
    moves: list[str] = []
    bad = quiet = 0
    while len(moves) < plies:
        best, cp, _ = go(e, f"position fen {fen}" + (" moves " + " ".join(moves) if moves else ""), f"nodes {nodes}")
        if best == "(none)":
            break
        moves.append(best)
        if each:
            each(len(moves))
        bad = bad + 1 if abs(cp) >= 600 else 0
        quiet = quiet + 1 if abs(cp) <= 20 else 0
        if bad >= 6 or (len(moves) >= 68 and quiet >= 16):
            break
    return moves


def parallel(n: int, work) -> None:
    errors: list[Exception] = []

    def guarded(i: int) -> None:
        try:
            work(i)
        except Exception as e:  # noqa: BLE001 - raised again below
            errors.append(e)
    threads = [threading.Thread(target=guarded, args=(i,), daemon=True) for i in range(n)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    if errors:
        raise errors[0]


def openings(offset: int, n: int) -> list[str]:
    lines = lab.opening_file("screen")[0].read_text(encoding="utf-8").splitlines()
    return [lines[(offset + i) % len(lines)] for i in range(n)]


def collect(a: argparse.Namespace) -> None:
    DIR.mkdir(parents=True, exist_ok=True)
    fens = openings(a.offset, a.games)

    def work(i: int) -> None:
        e = spsa.Engine(a.engine)

        def look(ply: int) -> None:
            if ply % 16 == 0:
                e.send("prior add")
                e.read("prior")
        for fen in fens[i::a.workers]:
            self_play(e, fen, a.nodes, look)
        e.send(f"prior save {DIR / f'part{i}.bin'}")
        assert "priorok" in e.read("prior")[0]
        e.close()
    parallel(a.workers, work)
    total = sum(np.fromfile(DIR / f"part{i}.bin", dtype=np.float32) for i in range(a.workers))
    total.tofile(DIR / a.out)
    print(f"{a.games} games in {DIR / a.out}")


def make(a: argparse.Namespace) -> None:
    raw = np.fromfile(DIR / a.source, dtype=np.float32)
    sums, counts = split(raw[:SIZE].astype(np.float64)), split(raw[SIZE:].astype(np.float64))
    out = []
    for name in SHAPES:
        s, n = sums[name] + mirror(name, sums[name]), counts[name] + mirror(name, counts[name])
        mean = np.divide(s, n, out=np.zeros_like(s), where=n > 0)
        parent, base = np.full(mean.shape, float(FILL[name])), s.sum() / n.sum()
        if name in ("cont", "corr") and a.marginal:
            # What is known about a move without the previous one
            axes = tuple(range(mean.ndim - 2))
            ms, mn = s.sum(axis=axes), n.sum(axis=axes)
            m = np.divide(ms + base * 20, mn + 20)
            parent = parent + a.marginal * np.broadcast_to(m - base, mean.shape)
        value = parent + (np.where(n > 0, mean, parent) - parent) * n / (n + a.kappa) * a.strength
        if a.only and name not in a.only.split(","):
            value = np.full(mean.shape, float(FILL[name]))
        limit = LIMIT[name] - 1
        out.append(np.clip(np.rint(value), -limit, limit).astype(np.int16).ravel())
        seen = n > 0
        print(f"{name:8s} fill {FILL[name]:6d}  touched {seen.mean():6.1%}  mean {base:8.1f}  "
              f"spread {np.sqrt(np.average((mean[seen] - base) ** 2, weights=n[seen])):8.1f}")
    np.concatenate(out).tofile(DIR / a.out)
    print("wrote", DIR / a.out)


def measure(a: argparse.Namespace) -> None:
    """Nodes to a fixed depth along games the tables have not seen, relative to empty tables."""
    path = DIR / f"games-{a.offset}-{a.games}.txt"
    variants = ["", *a.files]
    if not path.exists():
        fens, lines = openings(a.offset, a.games), {}

        def play(i: int) -> None:
            e = spsa.Engine(a.engine)
            for k in range(i, len(fens), a.workers):
                lines[k] = fens[k] + ";" + " ".join(self_play(e, fens[k], 8000, plies=100))
            e.close()
        parallel(a.workers, play)
        path.write_text("\n".join(lines[k] for k in sorted(lines)) + "\n", encoding="utf-8", newline="\n")
    games = [line.split(";") for line in path.read_text(encoding="utf-8").splitlines()]
    nodes: dict[str, dict] = {v: {} for v in variants}
    jobs = [(v, g) for g in range(len(games)) for v in variants]
    lock = threading.Lock()

    def work(_: int) -> None:
        e, loaded = spsa.Engine(a.engine), ""
        while True:
            with lock:
                if not jobs:
                    break
                v, g = jobs.pop(0)
            if v != loaded:
                e.send(f"prior load {DIR / v}" if v else "prior load none")
                e.read("prior")
                loaded = v
            fen, moves = games[g][0], games[g][1].split()
            e.new_game()
            for ply in range(g % 2, min(len(moves), a.plies), 2):
                position = f"position fen {fen}" + (" moves " + " ".join(moves[:ply]) if ply else "")
                nodes[v][g, ply] = go(e, position, f"depth {a.depth}")[2]
        e.close()
    parallel(a.workers, work)
    blocks = [(0, 4), (4, 12), (12, 24), (24, 40), (40, 100), (0, 100)]
    print("change of nodes to depth", a.depth, "by ply, with 95% error over games")
    print(f"{'':28s}" + "".join(f"{f'{lo}-{hi - 1}':>15s}" for lo, hi in blocks[:-1]) + f"{'all':>15s}")
    for v in variants[1:]:
        cells = []
        for lo, hi in blocks:
            by_game: dict[int, list[float]] = {}
            for (g, ply), n in nodes[v].items():
                if lo <= ply < hi and n and nodes[""].get((g, ply)):
                    by_game.setdefault(g, []).append(math.log(n / nodes[""][g, ply]))
            m = [statistics.fmean(x) for x in by_game.values()]
            cells.append(f"{100 * statistics.fmean(m):+6.1f} +/-{196 * statistics.stdev(m) / math.sqrt(len(m)):4.1f}"
                         if len(m) > 2 else "")
        print(f"{v:28s}" + "".join(f"{c:>15s}" for c in cells))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("collect")
    p.add_argument("--engine", default="bobby-tune")
    p.add_argument("--games", type=int, default=600)
    p.add_argument("--nodes", type=int, default=8000)
    p.add_argument("--offset", type=int, default=400000)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--out", default="sums.bin")
    p = sub.add_parser("make")
    p.add_argument("out")
    p.add_argument("--source", default="sums.bin")
    p.add_argument("--strength", type=float, default=1)
    p.add_argument("--kappa", type=float, default=4)
    p.add_argument("--marginal", type=float, default=0)
    p.add_argument("--only", default="")
    p = sub.add_parser("measure")
    p.add_argument("files", nargs="+")
    p.add_argument("--engine", default="bobby-tune")
    p.add_argument("--games", type=int, default=60)
    p.add_argument("--plies", type=int, default=60)
    p.add_argument("--depth", type=int, default=11)
    p.add_argument("--offset", type=int, default=590000)
    p.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    {"collect": collect, "make": make, "measure": measure}[a.cmd](a)


if __name__ == "__main__":
    main()
