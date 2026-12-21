#!/usr/bin/env python3
"""Record Bobby analysing a few positions, for the interactive board on the website.

Every number on that board is engine output stored by this script. The engine also serves as
the rules oracle: `go perft 1` lists the legal moves, which is all that SAN notation needs.

    python tools/site/record_analysis.py work/engines/bobby.exe site/data/analysis.json
"""
import json
import pathlib
import re
import subprocess
import sys

POSITIONS = [
    {"name": "Byrne v Fischer, 1956", "note": "New York. Black leaves the queen to be taken.",
     "moves": "g1f3 g8f6 c2c4 g7g6 b1c3 f8g7 d2d4 e8g8 c1f4 d7d5 d1b3 d5c4 b3c4 c7c6 e2e4 b8d7 a1d1 d7b6 c4c5 c8g4 "
              "f4g5 b6a4 c5a3 a4c3 b2c3 f6e4 g5e7 d8b6 f1c4 e4c3 e7c5 f8e8 e1f1",
     "played": "Be6"},
    {"name": "Topalov v Shirov, 1998", "note": "Linares. Two pawns up is not enough by itself.",
     "fen": "8/8/4kpp1/3p1b2/p6P/2B5/6P1/6K1 b - - 0 47", "played": "Bh3"},
    {"name": "Fischer v Benko, 1963", "note": "New York. White stops the f-pawn before attacking.",
     "moves": "e2e4 g7g6 d2d4 f8g7 b1c3 d7d6 f2f4 g8f6 g1f3 e8g8 f1d3 c8g4 h2h3 g4f3 d1f3 b8c6 c1e3 e7e5 d4e5 d6e5 "
              "f4f5 g6f5 f3f5 c6d4 f5f2 f6e8 e1g1 e8d6 f2g3 g8h8 g3g4 c7c6 g4h5 d8e8 e3d4 e5d4",
     "played": "Rf6"},
    {"name": "Réti, 1921", "note": "A study. The king chases two aims at once.",
     "fen": "7K/8/k1P5/7p/8/8/8/8 w - - 0 1", "played": "Kg7"},
]
START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


class Engine:
    def __init__(self, path):
        self.p = subprocess.Popen([str(pathlib.Path(path).resolve())], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        self.name = next(l for l in self.ask("uci", "uciok") if l.startswith("id name"))[8:]

    def ask(self, command, end):
        self.p.stdin.write(command + "\n")
        self.p.stdin.flush()
        out = []
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("engine stopped")
            out.append(line.rstrip("\n"))
            if line.startswith(end):
                return out

    def legal(self, position):
        self.p.stdin.write(position + "\n")
        out = self.ask("go perft 1", "Nodes searched")
        return [m.group(1) for l in out if (m := re.match(r"([a-h][1-8][a-h][1-8][qrbn]?): 1$", l))]

    def board(self, position):
        self.p.stdin.write(position + "\n")
        out = self.ask("d", "Checkers")
        return next(l[5:] for l in out if l.startswith("Fen: ")), out[-1][9:].strip()


def san(engine, base, moves, move):
    """Standard algebraic notation for `move` after `moves`."""
    pos = f"position fen {base}" + (" moves " + " ".join(moves) if moves else "")
    fen, _ = engine.board(pos)
    grid = {}
    for r, row in enumerate(fen.split()[0].split("/")):
        f = 0
        for c in row:
            if c.isdigit():
                f += int(c)
            else:
                grid["abcdefgh"[f] + str(8 - r)] = c
                f += 1
    src, dst, piece = move[:2], move[2:4], grid[move[:2]].upper()
    if piece == "K" and abs(ord(src[0]) - ord(dst[0])) == 2:
        text = "O-O" if dst[0] == "g" else "O-O-O"
    else:
        capture = dst in grid or (piece == "P" and src[0] != dst[0])
        if piece == "P":
            text = (src[0] + "x" if capture else "") + dst + ("=" + move[4].upper() if len(move) > 4 else "")
        else:
            rivals = [m for m in engine.legal(pos) if m[2:4] == dst and m[:2] != src and grid[m[:2]].upper() == piece]
            hint = ""
            if rivals:
                if all(m[0] != src[0] for m in rivals):
                    hint = src[0]
                elif all(m[1] != src[1] for m in rivals):
                    hint = src[1]
                else:
                    hint = src
            text = piece + hint + ("x" if capture else "") + dst
    after = f"position fen {base} moves " + " ".join(moves + [move])
    _, checkers = engine.board(after)
    if checkers:
        text += "+" if engine.legal(after) else "#"
    return text


def main():
    path, out = sys.argv[1], pathlib.Path(sys.argv[2])
    movetime = int(sys.argv[3]) if len(sys.argv) > 3 else 20000
    engine = Engine(path)
    for option in ("Threads value 1", "Hash value 256"):
        engine.p.stdin.write(f"setoption name {option}\n")
    result = {"engine": engine.name, "threads": 1, "hash": 256, "movetime": movetime, "positions": []}
    for q in POSITIONS:
        fen, _ = engine.board("position startpos moves " + q["moves"]) if "moves" in q else (q["fen"], "")
        engine.ask("ucinewgame\nisready", "readyok")
        engine.p.stdin.write(f"position fen {fen}\n")
        lines, best = {}, ""
        for line in engine.ask(f"go movetime {movetime}", "bestmove"):
            m = re.match(r"info depth (\d+) seldepth (\d+) multipv 1 score (cp|mate) (-?\d+) nodes (\d+) nps (\d+) "
                         r"hashfull \d+ tbhits \d+ time (\d+) pv (.+)", line)
            if m:
                d, sd, kind, v, nodes, nps, ms, pv = m.groups()
                lines[int(d)] = {"d": int(d), "sd": int(sd), "k": kind, "v": int(v), "n": int(nodes), "nps": int(nps),
                                 "ms": int(ms), "pv": pv.split()[:12]}
            if line.startswith("bestmove"):
                best = line.split()[1]
        cache = {}
        for x in lines.values():
            x["san"] = []
            for i, mv in enumerate(x["pv"]):
                key = " ".join(x["pv"][:i + 1])
                if key not in cache:
                    cache[key] = san(engine, fen, x["pv"][:i], mv)
                x["san"].append(cache[key])
        result["positions"].append({"name": q["name"], "note": q["note"], "fen": fen, "played": q["played"],
                                    "lines": [lines[d] for d in sorted(lines)]})
        last = lines[max(lines)]
        found = next((x["d"] for x in lines.values() if all(y["san"][0].rstrip("+#") == q["played"] for y in lines.values() if y["d"] >= x["d"])), None)
        print(f"{q['name']:26s} depth {last['d']} {last['k']} {last['v']} {' '.join(last['san'][:4])}  settles on {q['played']} at depth {found}  best {best}", flush=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, separators=(",", ":")), encoding="utf-8")
    print(f"{out}: {out.stat().st_size // 1024} KiB")


if __name__ == "__main__":
    main()
