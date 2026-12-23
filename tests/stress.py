#!/usr/bin/env python3
"""Stress test: random positions, limits, options and clocks for as long as you like.

    python tests/stress.py path/to/engine [--seconds 60] [--jobs 2] [--seed 1] [--sanitized]

Every round searches random positions with random limits, threads and MultiPV, and plays a few moves
on a clock that runs badly. Moves have to be legal, the engine must not stop, and its memory must
not grow. An engine built with -DBOBBY_TUNE also gets random values for all adaptive parameters in
every round. Use such a build with sanitizers and asserts to catch undefined behaviour as well:

    make -C src build ARCH=x86-64-avx2 debug=yes sanitize="address undefined" CXXFLAGS=-DBOBBY_TUNE

debug=yes turns link-time optimisation off, which LLVM 23 cannot combine with the address sanitizer
on Windows. That sanitizer holds on to freed memory, so its builds need --sanitized, which leaves
out the check of the memory.
"""
import argparse
import random
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bobby import Engine, START  # noqa: E402

POSITIONS = [
    START,
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
    "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
    "8/8/8/8/5kp1/P7/8/1K1N4 w - - 0 1",                      # few pieces
    "8/8/8/5N2/8/p7/8/2NK3k w - - 0 1",                       # two knights against a pawn
    "8/3k4/8/8/8/4B3/4KB2/2B5 w - - 0 1",                     # winning material, no pawns
    "7k/7P/6K1/8/3B4/8/8/8 b - - 0 1",                        # stalemate
    "6k1/3b3r/1p1p4/p1n2p2/1PPNpP1q/P3Q1p1/1R1RB1P1/5K2 b - - 0 1",
    "8/8/1p1r1k2/p1pPN1p1/P3KnP1/1P6/8/3R4 b - - 0 1",        # zugzwang
    "5rk1/q6p/2p3bR/1pPp1rP1/1P1Pp3/P3B1Q1/1K3P2/R7 w - - 93 90",  # close to the fifty-move rule
    "4rrk1/1p1nq3/p7/2p1P1pp/3P2bp/3Q1Bn1/PPPB4/1K2R1NR w - - 40 21",
    "r1bq1rk1/ppp1nppp/4n3/3p3Q/3P4/1BP1B3/PP1N2PP/R4RK1 w - - 1 16",
]


def options(engine: Engine) -> dict[str, tuple[int, int]]:
    engine.send("uci")
    found = {}
    for line in engine.until("uciok"):
        m = re.match(r"option name (shallow_\w+|ShallowEnd|DeepStart) type spin default -?\d+ min (-?\d+) max (-?\d+)", line)
        if m:
            found[m[1]] = int(m[2]), int(m[3])
    return found


def memory(engine: Engine) -> float:
    """Private memory of the engine in megabytes with the smallest settings, or 0 where it cannot be read."""
    engine.send("setoption name Threads value 1", "setoption name Hash value 1", "ucinewgame", "isready")
    engine.until("readyok")
    if sys.platform == "win32":
        import ctypes
        size = ctypes.sizeof(ctypes.c_size_t)
        info = (ctypes.c_size_t * 11)()  # PROCESS_MEMORY_COUNTERS_EX: two 32-bit numbers, then nine sizes
        ctypes.cast(info, ctypes.POINTER(ctypes.c_uint32))[0] = 8 + 9 * size
        ok = ctypes.windll.kernel32.K32GetProcessMemoryInfo(ctypes.c_void_p(int(engine.p._handle)), info, 8 + 9 * size)
        return info[9] / 2**20 if ok else 0.0
    if sys.platform in ("cygwin", "msys"):
        return 0.0  # this Python only knows the resident memory, which grows as the network is read
    status = Path(f"/proc/{engine.p.pid}/status")
    return int(re.search(r"VmRSS:\s+(\d+)", status.read_text())[1]) / 1024 if status.exists() else 0.0


def legal_moves(engine: Engine) -> list[str]:
    engine.send("go perft 1")
    return [m[1] for m in (re.match(r"([a-h][1-8][a-h][1-8][qrbn]?): 1$", x) for x in engine.until("Nodes searched")) if m]


def clock_game(engine: Engine, rng: random.Random) -> int:
    """A few moves of one game with a random clock, increment, delay between the moves and period."""
    position, moves = f"position fen {rng.choice(POSITIONS)}", []
    clock, inc = rng.choice((-50, 1, 30, 200, 900)), rng.choice((0, 1, 10))
    delay, period = rng.choice((0, 3, 60)), rng.choice((0, 0, 0, 3))
    for n in range(rng.choice((2, 6))):
        engine.send(position + (" moves " + " ".join(moves) if moves else ""))
        legal = legal_moves(engine)
        if not legal:
            return n
        t = time.monotonic()
        other = rng.choice((1, clock, 5000))
        engine.send(f"go wtime {clock if n % 2 == 0 else other} btime {other if n % 2 == 0 else clock} winc {inc} binc {inc}"
                    + (f" movestogo {period - n % period}" if period else ""))
        best = engine.until("bestmove", 60)
        assert not any("runtime error" in x for x in best), "\n".join(best[-5:])
        move = best[-1].split()[1]
        assert move in legal, (position, moves, best[-1], clock, inc, delay, period)
        clock += inc - delay - int(1000 * (time.monotonic() - t))
        clock = clock or 1  # exactly 0 means that there is no clock
        moves.append(move)
    return n + 1


def worker(path: str, seed: int, until: float, sanitized: bool) -> tuple[int, int, float, float]:
    rng = random.Random(seed)
    engine = Engine(path)
    ranges = options(engine)
    rounds = searches = 0
    first = 0.0
    while time.monotonic() < until:
        rounds += 1
        if rounds == 10:
            first = memory(engine)
        extreme = rng.random() < 0.5
        values = {n: rng.choice((lo, hi)) if extreme else rng.randint(lo, hi) for n, (lo, hi) in ranges.items()}
        if values and values["ShallowEnd"] >= values["DeepStart"]:
            values["ShallowEnd"], values["DeepStart"] = 16 * 256, 21 * 256
        for n, v in values.items():
            engine.send(f"setoption name {n} value {v}")
        engine.send(f"setoption name Threads value {rng.choice((1, 1, 1, 3))}",
                    f"setoption name MultiPV value {rng.choice((1, 1, 1, 4))}",
                    f"setoption name Hash value {rng.choice((1, 4, 16))}",
                    f"setoption name nodestime value {rng.choice((0, 0, 0, 20))}", "ucinewgame")
        for _ in range(4):
            position = f"position fen {rng.choice(POSITIONS)}"
            moves: list[str] = []
            for _ in range(rng.choice((0, 2, 9))):  # wander away from the known position
                engine.send(position + (" moves " + " ".join(moves) if moves else ""))
                legal = legal_moves(engine)
                if not legal:
                    break
                moves.append(rng.choice(legal))
            engine.send(position + (" moves " + " ".join(moves) if moves else ""))
            legal = legal_moves(engine)
            clock = rng.choice((1, 20, 200))
            engine.send("go " + rng.choice((f"nodes {rng.choice((1, 50, 2000, 20000))}", f"depth {rng.randint(1, 20)} nodes 50000",
                                            f"wtime {clock} btime {clock} winc 2 binc 2", f"movetime {rng.choice((1, 40))}")))
            try:
                best = engine.until("bestmove", 60)  # all limits above end within a second or two
            except AssertionError as e:
                raise AssertionError(f"seed {seed}, round {rounds}: {e}\n{position} moves {' '.join(moves)}\n{values}") from None
            assert not any("runtime error" in x for x in best), "\n".join(best[-5:])
            move = best[-1].split()[1]
            assert (move in legal) if legal else move == "(none)", (position, moves, best[-1], values)
            searches += 1
        try:
            searches += clock_game(engine, rng)
        except AssertionError as e:
            raise AssertionError(f"seed {seed}, round {rounds}: {e}\n{values}") from None
    last = memory(engine)
    assert sanitized or not first or last < first + 4, f"memory grew from {first:.1f} to {last:.1f} MB"
    engine.close()
    return rounds, searches, first, last


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("engine")
    p.add_argument("--seconds", type=float, default=60)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--sanitized", action="store_true", help="the engine has sanitizers, so do not check its memory")
    a = p.parse_args()
    until = time.monotonic() + a.seconds
    with ThreadPoolExecutor(a.jobs) as pool:
        done = list(pool.map(lambda i: worker(str(Path(a.engine).resolve()), a.seed + i, until, a.sanitized), range(a.jobs)))
    print(f"passed: {sum(d[0] for d in done):,} rounds, {sum(d[1] for d in done):,} searches, memory "
          + ", ".join(f"{d[2]:.1f} to {d[3]:.1f} MB" for d in done))


if __name__ == "__main__":
    main()
