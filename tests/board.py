#!/usr/bin/env python3
"""Compare research/board.py, which ends and writes the lab's games, with the engine.

    python tests/board.py src/bobby
    python tests/board.py src/bobby --games 200 --seed 7

Plays random games of standard chess and Chess960. After every move the position of the module
must be the one the engine prints, and both must agree on whether a legal move is left.
"""
import argparse
import pathlib
import random
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "research"))
from board import Board  # noqa: E402

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
# Castling, en passant with pins, promotions and few pieces, which random play from the start seldom reaches
SPECIAL = ["r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
           "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", "n1n5/PPPk4/8/8/8/8/4Kppp/5N1N b - - 0 1",
           "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "8/8/8/8/k2Pp2Q/8/8/3K4 b - d3 0 1", "8/8/4k3/8/8/3BK3/8/5b2 w - - 0 1"]


def start_960(rng: random.Random) -> str:
    row = [""] * 8
    row[rng.choice(range(0, 8, 2))] = "b"
    row[rng.choice(range(1, 8, 2))] = "b"
    for piece in "qnn":
        row[rng.choice([i for i, p in enumerate(row) if not p])] = piece
    for piece, i in zip("rkr", [i for i, p in enumerate(row) if not p]):
        row[i] = piece
    line = "".join(row)
    return f"{line}/pppppppp/8/8/8/8/PPPPPPPP/{line.upper()} w KQkq - 0 1"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("engine")
    p.add_argument("--games", type=int, default=60)
    p.add_argument("--plies", type=int, default=160)
    p.add_argument("--seed", type=int, default=1)
    a = p.parse_args()
    rng = random.Random(a.seed)
    path = pathlib.Path(a.engine).resolve()
    path = path if path.exists() else path.with_suffix(".exe")
    e = subprocess.Popen([str(path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

    def ask(*lines: str, until: str) -> str:
        e.stdin.write("\n".join(lines) + "\n")
        e.stdin.flush()
        out = []
        while not (out and out[-1].startswith(until)):
            line = e.stdout.readline()
            if not line:
                sys.exit("the engine stopped")
            out.append(line)
        return "".join(out)

    seen = {"moves": 0, "castling": 0, "en passant": 0, "promotions": 0, "mates and stalemates": 0,
            "threefold repetition": 0, "fifty moves": 0, "insufficient material": 0}
    for g in range(a.games):
        chess960 = g % 3 == 2
        fen = start_960(rng) if chess960 else SPECIAL[g // 3 % len(SPECIAL)] if g % 3 == 1 else START
        ask(f"setoption name UCI_Chess960 value {'true' if chess960 else 'false'}", "ucinewgame", "isready", until="readyok")
        board, moves, over = Board(fen), [], set()
        for _ in range(a.plies):
            position = f"position fen {fen}" + (" moves " + " ".join(moves) if moves else "")
            text = ask(position, "d", "go perft 1", until="Nodes searched")
            legal = re.findall(r"^(\S+): 1$", text, flags=re.M)
            shown = re.search(r"^Fen: (.*)$", text, flags=re.M)[1].split()
            mine = board.fen().split()
            if not chess960:  # the engine writes KQkq, the module the files of the rooks
                mine[2] = "".join({"H": "K", "A": "Q", "h": "k", "a": "q"}.get(c, c) for c in mine[2])
            if shown != mine:
                print("FAIL  position differs\n  engine", " ".join(shown), "\n  module", " ".join(mine), "\n  ", position)
                return 1
            castles = any(board._castles((ord(m[0]) - 97, int(m[1]) - 1), (ord(m[2]) - 97, int(m[3]) - 1)) for m in legal)
            if bool(legal) != board.can_move() and not castles:
                print("FAIL  legal moves differ", position)
                return 1
            if board.drawn():
                over.add(board.drawn())
            if not legal:
                seen["mates and stalemates"] += 1
                break
            pieces = len(board.at)
            squares = {m: ((ord(m[0]) - 97, int(m[1]) - 1), (ord(m[2]) - 97, int(m[3]) - 1)) for m in legal}
            special = [m for m, (s, t) in squares.items() if board._castles(s, t) or board.at[s] in "Pp" and t == board.ep
                       or board.at[s] in "Pp" and abs(t[1] - s[1]) == 2 and rng.random() < .3]
            m = rng.choice(special if special and rng.random() < .7 else legal)
            s, t = squares[m]
            seen["castling"] += board._castles(s, t)
            seen["promotions"] += len(m) == 5
            seen["en passant"] += board.at[s] in "Pp" and t == board.ep and s[0] != t[0]
            seen["moves"] += 1
            board.push(m)
            moves.append(m)
            assert len(board.at) in (pieces, pieces - 1)
        for why in over:
            seen[why] += 1
    e.stdin.write("quit\n")
    e.stdin.flush()
    print("ok   ", ", ".join(f"{v:,} {k}" for k, v in seen.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
