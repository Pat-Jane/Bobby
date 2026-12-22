#!/usr/bin/env python3
"""Regression tests for Bobby. Needs only Python 3 and a compiled engine.

    python tests/bobby.py src/bobby [--bench N] [--jobs N]

Covers what Bobby changes (the adaptive search and its off switch), the rules of chess, and the
parts of the UCI protocol that chess interfaces rely on. Upstream's own tests cover the rest.
"""
import argparse
import os
import queue
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

# Bench of the Stockfish commit that Bobby is based on. With Adaptive Search off, the search has
# to be exactly this one. Update it together with every merge from upstream.
UPSTREAM_BENCH = 2363272

# The same for time management: nodes used by one side in the first twelve moves of LINE, on a
# clock of 1+0.01 that counts 1,000 nodes as a millisecond. The second value is Bobby's own. As
# long as it and the bench stay the same, so do the games of the recorded matches.
UPSTREAM_CLOCK = 202086
CLOCK = 344595
LINE = ("e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1 f8e7 f1e1 b7b5 a4b3 d7d6 c2c3 e8g8 h2h3 c6a5 b3c2 c7c5 "
        "d2d4 d8c7 b1d2 c5d4").split()

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
PERFT = [  # position, depth, nodes, Chess960
    (START, 5, 4865609, False),
    ("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 4, 4085603, False),   # castling, pins
    ("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 5, 674624, False),                                # en passant pins
    ("r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 4, 422333, False),          # promotions
    ("rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 4, 2103487, False),
    ("r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10", 4, 3894594, False),
    ("rr6/2kpp3/1ppnb1p1/p2Q1q1p/P4P1P/1PNN2P1/2PP4/1K2RR2 b E - 2 19", 4, 2237725, True),
    ("rr6/2kpp3/1ppnb1p1/p4q1p/P4P1P/1PNN2P1/2PP2Q1/1K2RR2 w E - 1 19", 4, 2098209, True),
]


class Engine:
    def __init__(self, path, args=()):
        self.p = subprocess.Popen([os.path.abspath(path), *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, encoding="utf-8", bufsize=1)
        self.lines = queue.Queue()
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self):
        for line in self.p.stdout:
            self.lines.put(line.rstrip("\n"))
        self.lines.put(None)

    def send(self, *commands):
        self.p.stdin.write("\n".join(commands) + "\n")
        self.p.stdin.flush()

    def until(self, prefix, timeout=60):
        out, end = [], time.monotonic() + timeout
        while True:
            try:
                line = self.lines.get(timeout=max(0.01, end - time.monotonic()))
            except queue.Empty:
                raise AssertionError(f"no '{prefix}' within {timeout} s; last lines: {out[-3:]}")
            if line is None:
                raise AssertionError(f"engine stopped with code {self.p.wait()}; last lines: {out[-3:]}")
            out.append(line)
            if line.startswith(prefix):
                return out

    def ready(self):
        self.send("isready")
        self.until("readyok")

    def search(self, position, go, timeout=60):
        """Return the best move and the last scored line per multipv index."""
        self.send(f"position {position}", f"go {go}")
        return self.result(timeout)

    def result(self, timeout=60):
        out = self.until("bestmove", timeout)
        last = {}
        for line in out:
            m = re.search(r" depth (\d+) .*?multipv (\d+) score (cp|mate) (-?\d+)(?: (?:lower|upper)bound)? nodes (\d+).*? pv (\S.*)", line)
            if m:
                last[int(m[2])] = {"depth": int(m[1]), "kind": m[3], "value": int(m[4]), "nodes": int(m[5]), "pv": m[6].split()}
            elif re.search(r" score (cp|mate) (-?\d+)", line) and 1 not in last:  # mated or stalemated: no pv
                k = re.search(r" score (cp|mate) (-?\d+)", line)
                last[1] = {"depth": 0, "kind": k[1], "value": int(k[2]), "nodes": 0, "pv": []}
        return out[-1].split()[1], last

    def close(self):
        if self.p.poll() is None:
            self.send("quit")
        assert self.p.wait(10) == 0, f"exit code {self.p.returncode}"


def bench(path, *options):
    """Bench signature of the whole engine, optionally with options set beforehand."""
    e = Engine(path)
    e.send(*[f"setoption name {n} value {v}" for n, v in options], "bench")
    out = e.until("Nodes searched", 600)
    signature = int(re.search(r"(\d+)\s*$", out[-1])[1])
    e.until("Nodes/second", 10)
    e.close()
    return signature


def clock_signature(path, *options, base=1000, inc=10):
    """Nodes used over the moves of LINE. In this mode the engine keeps its own clock, so no two runs differ."""
    e = Engine(path)
    e.send(*[f"setoption name {n} value {v}" for n, v in (*options, ("nodestime", 1000))], "ucinewgame")
    used = []
    for ply in range(0, len(LINE), 2):
        e.send("position startpos" + " moves " * bool(ply) + " ".join(LINE[:ply]),
               f"go wtime {base} btime {base} winc {inc} binc {inc}")
        used.append(int(re.findall(r" nodes (\d+)", "\n".join(e.until("bestmove")))[-1]))
    e.close()
    return sum(used)


TESTS = []


def test(f):
    TESTS.append(f)
    return f


@test
def identity(path, a):
    """The engine says what it is and where it comes from"""
    e = Engine(path)
    e.send("uci")
    out = e.until("uciok")
    text = "\n".join(out)
    assert re.search(r"^id name Bobby ", text, re.M), "id name"
    assert re.search(r"^id author .*Stockfish developers", text, re.M), "id author must credit Stockfish"
    for name in ("Threads", "Hash", "Ponder", "MultiPV", "UCI_Chess960", "UCI_ShowWDL", "SyzygyPath", "Move Overhead",
                 "Adaptive Search"):
        assert f"option name {name} type" in text, f"option {name}"
    assert "option name Adaptive Search type check default true" in text
    e.send("compiler")
    assert any("Derived from" in line and "Stockfish" in line for line in e.until("Compilation settings", 10))
    e.close()


@test
def adaptive_off_is_upstream(path, a):
    """With Adaptive Search off, the search is exactly upstream's"""
    got = bench(path, ("Adaptive Search", "false"))
    assert got == UPSTREAM_BENCH, f"bench {got}, upstream {UPSTREAM_BENCH}"


@test
def adaptive_on_signature(path, a):
    """With Adaptive Search on, the signature is the recorded one and switching back restores it"""
    first = bench(path)
    if a.bench:
        assert first == a.bench, f"bench {first}, expected {a.bench}"
    again = bench(path, ("Adaptive Search", "false"), ("Adaptive Search", "true"))
    assert first == again, f"bench {first} and {again} after switching off and on"


@test
def clock_off_is_upstream(path, a):
    """With Adaptive Search off, the clock is spent exactly as upstream spends it"""
    got = clock_signature(path, ("Adaptive Search", "false"))
    assert got == UPSTREAM_CLOCK, f"{got} nodes, upstream {UPSTREAM_CLOCK}"


@test
def clock_on_signature(path, a):
    """With Adaptive Search on, short games are planned as in the recorded matches"""
    got = clock_signature(path)
    assert got == CLOCK, f"{got} nodes, expected {CLOCK}"


@test
def no_increment(path, a):
    """Without an increment, the first moves leave more on the clock than upstream leaves"""
    on = clock_signature(path, base=10000, inc=0)
    off = clock_signature(path, ("Adaptive Search", "false"), base=10000, inc=0)
    assert on < 0.8 * off, f"{on} nodes, upstream {off}"
    return f"{on / 1e6:.2f} instead of {off / 1e6:.2f} seconds for twelve moves of a game in ten"


@test
def reproducible(path, a):
    """One thread and a node limit give the same search every time"""
    runs = []
    for _ in range(2):
        e = Engine(path)
        seen = []
        for moves in ("", " moves e2e4 e7e6"):
            e.send(f"position startpos{moves}", "go nodes 150000")
            seen += [re.sub(r" (nps|time) \d+", "", line) for line in e.until("bestmove") if " pv " in line]
        e.close()
        runs.append(seen)
    assert runs[0] == runs[1], "two identical searches differ"


@test
def perft(path, a):
    """Legal moves: castling, en passant, promotions, Chess960"""
    e = Engine(path)
    for fen, depth, nodes, frc in PERFT:
        e.send(f"setoption name UCI_Chess960 value {'true' if frc else 'false'}", f"position fen {fen}", f"go perft {depth}")
        got = int(e.until("Nodes searched", 120)[-1].split(":")[1])
        assert got == nodes, f"{fen}: {got}, expected {nodes}"
    e.close()


@test
def game_ends(path, a):
    """Checkmate, stalemate and the fifty-move rule"""
    e = Engine(path)
    best, info = e.search("fen rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3", "depth 5")
    assert best == "(none)" and info[1]["kind"] == "mate" and info[1]["value"] == 0, "checkmate"
    best, info = e.search("fen 7k/5Q2/6K1/8/8/8/8/8 b - - 0 1", "depth 5")
    assert best == "(none)" and info[1] == {**info[1], "kind": "cp", "value": 0}, "stalemate"
    # A queen up, but any quiet move completes the fifty: only the draw is left
    _, info = e.search("fen 7k/8/8/8/8/8/8/KQ6 w - - 99 120", "depth 12")
    assert info[1]["kind"] == "cp" and abs(info[1]["value"]) <= 1, f"fifty-move rule: {info[1]}"
    # The same position two halfmoves earlier in the count is an easy win
    _, info = e.search("fen 7k/8/8/8/8/8/8/KQ6 w - - 0 1", "depth 16")
    assert info[1]["kind"] == "mate" or info[1]["value"] > 500, f"queen ending: {info[1]}"
    e.close()


@test
def repetition(path, a):
    """A move that repeats the position for the third time is scored as a draw"""
    e = Engine(path)
    shuffle = "g1f3 g8f6 f3g1 f6g8 g1f3 g8f6 f3g1"
    e.send(f"position startpos moves {shuffle}", "go depth 8 searchmoves f6g8")
    best, info = e.result()
    assert best == "f6g8" and abs(info[1]["value"]) <= 1, f"threefold repetition: {info[1]}"
    e.close()


@test
def mates(path, a):
    """Finds short mates and a promotion to a knight"""
    e = Engine(path)
    best, info = e.search("fen 6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1", "depth 6")
    assert best == "d1d8" and info[1]["kind"] == "mate" and info[1]["value"] == 1, "back rank"
    best, info = e.search("fen rnbqk1nr/ppp2ppp/8/4P3/1BP5/8/PP2KpPP/RN1Q1BNR b kq - 1 7", "depth 14")
    assert best == "f2g1n", f"the Lasker trap needs a knight, not {best}"
    best, info = e.search("fen kbK5/pp6/1P6/8/8/8/8/R7 w - - 0 1", "depth 18")
    assert best == "a1a6" and info[1]["kind"] == "mate" and info[1]["value"] == 2, "Morphy's problem"
    e.close()


@test
def multipv(path, a):
    """MultiPV gives distinct moves in order of their score"""
    e = Engine(path)
    e.send("setoption name MultiPV value 5")
    best, info = e.search("startpos", "depth 12")
    assert sorted(info) == [1, 2, 3, 4, 5], sorted(info)
    first = [info[i]["pv"][0] for i in range(1, 6)]
    assert len(set(first)) == 5 and first[0] == best, first
    scores = [info[i]["value"] for i in range(1, 6)]
    assert scores == sorted(scores, reverse=True), scores
    e.close()


@test
def limits(path, a):
    """searchmoves, depth, nodes, movetime, clock, infinite, stop and ponder"""
    e = Engine(path)
    e.send("position startpos", "go depth 8 searchmoves a2a3 h2h3")
    assert e.result()[0] in ("a2a3", "h2h3"), "searchmoves"
    _, info = e.search("startpos", "depth 9")
    assert info[1]["depth"] == 9, "depth limit"
    _, info = e.search("startpos", "nodes 60000")
    assert info[1]["nodes"] <= 62000, f"node limit: {info[1]['nodes']}"
    t = time.monotonic()
    e.search("startpos", "movetime 300")
    assert 0.2 < time.monotonic() - t < 3, "movetime"
    t = time.monotonic()
    e.search("startpos", "wtime 1000 btime 1000 winc 10 binc 10")
    assert time.monotonic() - t < 1, "a clock of one second must not run out"
    t = time.monotonic()
    e.search("startpos", "wtime 30 btime 30")
    assert time.monotonic() - t < 1, "very little time left"
    e.send("position startpos", "go infinite")
    time.sleep(0.4)
    assert not any(str(x).startswith("bestmove") for x in list(e.lines.queue)), "infinite ended by itself"
    t = time.monotonic()
    e.send("stop")
    e.result(10)
    assert time.monotonic() - t < 2, "stop"
    e.send("position startpos moves e2e4 e7e5", "go ponder wtime 1500 btime 1500 winc 0 binc 0")
    time.sleep(0.5)
    assert not any(str(x).startswith("bestmove") for x in list(e.lines.queue)), "pondering ended by itself"
    t = time.monotonic()
    e.send("ponderhit")
    e.result(10)
    assert time.monotonic() - t < 1.5, "ponderhit"
    e.send("position startpos", "go infinite")
    time.sleep(0.2)
    e.close()  # quit during a search


@test
def threads(path, a):
    """Several threads, changing thread counts and hash sizes between searches"""
    e = Engine(path)
    for n, mb in ((2, 16), (4, 64), (1, 1), (3, 32)):
        e.send(f"setoption name Threads value {n}", f"setoption name Hash value {mb}", "ucinewgame")
        e.ready()
        best, info = e.search("fen r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4", "nodes 200000")
        assert re.fullmatch(r"[a-h][1-8][a-h][1-8]", best) and info[1]["depth"] >= 5
    e.close()


@test
def chess960(path, a):
    """Castles by the Chess960 convention: the king takes its own rook"""
    e = Engine(path)
    e.send("setoption name UCI_Chess960 value true", "position fen 4k3/8/8/8/8/8/8/1R2K1R1 w GB - 0 1", "go perft 1")
    out = "\n".join(e.until("Nodes searched"))
    assert "e1g1: 1" in out and "e1b1: 1" in out, "castling moves"
    best, _ = e.search("fen bqnb1rkr/pp3ppp/3ppn2/2p5/5P2/P2P4/NPP1P1PP/BQ1BNRKR w HFhf - 2 9", "depth 10")
    assert re.fullmatch(r"[a-h][1-8][a-h][1-8][qrbn]?", best)
    e.close()


@test
def lag(path, a):
    """Survives a clock that loses most of the increment on every move"""
    engines, moves, clock = [Engine(path), Engine(path)], [], [1000, 1000]
    lowest = 1000
    for ply in range(160):
        side = ply & 1
        t = time.monotonic()
        best, _ = engines[side].search("startpos" + (" moves " + " ".join(moves) if moves else ""),
                                       f"wtime {clock[0]} btime {clock[1]} winc 10 binc 10", 20)
        clock[side] -= int(1000 * (time.monotonic() - t)) + 8
        lowest = min(lowest, clock[side])
        if not a.loose:
            assert clock[side] > 0, f"lost on time at ply {ply}"
        clock[side] = max(clock[side], 1) + 10
        if best == "(none)":
            break
        moves.append(best)
    for e in engines:
        e.close()
    return f"{len(moves)} plies, never below {lowest} ms"


@test
def game(path, a):
    """Plays whole games against itself, with and without an increment, and does not lose on time"""
    return "; ".join(f"3+{inc / 1000:g}: {self_play(path, a, 3000, inc)}" for inc in (20, 0))


def self_play(path, a, base, inc):
    e = Engine(path)
    moves, clock = [], [base, base]
    end = None
    for ply in range(400):
        side = ply & 1
        t = time.monotonic()
        best, info = e.search("startpos" + (" moves " + " ".join(moves) if moves else ""),
                              f"wtime {clock[0]} btime {clock[1]} winc {inc} binc {inc}", 20)
        clock[side] -= int(1000 * (time.monotonic() - t))
        if not a.loose:
            assert clock[side] > 0, f"lost on time at ply {ply}"
        clock[side] = max(clock[side], 1) + inc
        if best == "(none)":
            end = "mate or stalemate"
            break
        moves.append(best)
        if len(moves) > 60 and info.get(1, {}).get("value") == 0 and info[1]["kind"] == "cp":
            end = "draw"
            break
    assert len(moves) > 20, f"game of {len(moves)} plies"
    e.close()
    return f"{len(moves)} plies, {end or 'move limit'}"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("engine")
    p.add_argument("--bench", type=int, help="expected signature with Adaptive Search on")
    p.add_argument("--only", help="run the tests whose name contains this")
    p.add_argument("--jobs", type=int, default=2, help="tests to run side by side")
    p.add_argument("--loose", action="store_true", help="do not fail on slow clocks, for emulated or busy machines")
    a = p.parse_args()
    path = os.path.abspath(a.engine)
    if not os.path.exists(path) and os.path.exists(path + ".exe"):
        path += ".exe"

    def run(f):
        t = time.monotonic()
        try:
            note, ok = f(path, a) or f.__doc__, True
        except AssertionError as err:
            note, ok = err, False
        print(f"{'ok   ' if ok else 'FAIL '} {f.__name__:26s} {time.monotonic() - t:6.1f} s  {note}", flush=True)
        return ok

    chosen = [f for f in TESTS if not a.only or a.only in f.__name__]
    clocked = [f for f in chosen if f in (limits, lag, game)]  # these measure time, so they run alone
    with ThreadPoolExecutor(a.jobs) as pool:
        results = list(pool.map(run, [f for f in chosen if f not in clocked]))
    results += map(run, clocked)
    print("all tests passed" if all(results) else f"{results.count(False)} failed")
    sys.exit(not all(results))


if __name__ == "__main__":
    main()
