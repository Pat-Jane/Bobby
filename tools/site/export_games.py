#!/usr/bin/env python3
"""Export the games of the matches against Stockfish for the website. All of them, in playing order.

    python tools/site/export_games.py

Reads the matches that the benchmark table shows and their games in work/pgn, and writes
site/data/games: `index.json` with one letter for each game, and the moves in files of 100
openings each, which the page loads as they are needed. Three lines make an opening: the
position it starts from, then its two games. A game begins with

    W or B       the side Bobby had
    1, = or 0    Bobby's result
    a letter     how it ended, see ENDS
    the moves    two characters each, from and to, in the alphabet of SQUARES (a1, b1 ... h8);
                 a promotion adds *, +, . or ~ for queen, rook, bishop or knight

Before writing, the results are compared with the record of the match.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "research"))
import lab  # noqa: E402
import report  # noqa: E402
from board import Board, name, square  # noqa: E402

OUT = ROOT / "site" / "data" / "games"
SQUARES = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
PROMOTION = {"q": "*", "r": "+", "b": ".", "n": "~"}
ENDS = {"checkmate": "m", "stalemate": "s", "threefold repetition": "r", "fifty moves": "f", "insufficient material": "i"}
PER_FILE = 100


def pack(move: str) -> str:
    code = lambda s: SQUARES[ord(s[0]) - 97 + 8 * (int(s[1]) - 1)]
    return code(move[:2]) + code(move[2:4]) + (PROMOTION[move[4]] if len(move) > 4 else "")


def uci(board: Board, san: str) -> str:
    """The move that a word of standard notation means in this position."""
    text = san.rstrip("+#")
    side = lambda p: p if board.white else p.lower()
    if text.startswith("O-O"):
        king = next(s for s, p in board.at.items() if p == side("K"))
        return name(king) + name((6 if text == "O-O" else 2, king[1]))
    kind, file, rank, target, promotion = re.fullmatch(r"([NBRQK]?)([a-h]?)([1-8]?)x?([a-h][1-8])(?:=([NBRQ]))?", text).groups()
    b = square(target)
    up = 1 if board.white else -1
    found = []
    for a, p in board.at.items():
        if p != side(kind or "P") or file and a[0] != ord(file) - 97 or rank and a[1] != int(rank) - 1:
            continue
        if kind:
            can = board.reaches(a, b)
        elif a[0] == b[0]:
            can = b not in board.at and (b[1] - a[1] == up or b[1] - a[1] == 2 * up and (a[0], a[1] + up) not in board.at)
        else:
            can = board.reaches(a, b) and (b in board.at or b == board.ep)
        if can and board.legal(a, b):
            found.append(a)
    if len(found) != 1:
        raise ValueError(f"{san} fits {len(found)} moves in {board.fen()}")
    return name(found[0]) + target + (promotion or "").lower()


def from_lines(path: pathlib.Path):
    """Games of a match with a clock in nodes: consecutive lines share an opening."""
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        g = json.loads(line)
        yield n // 2, g["fen"], g["candidate_first"] == (g["fen"].split()[1] == "w"), g["score"], g["moves"].split()


def from_pgn(path: pathlib.Path):
    """Games of a match with a real clock. They are listed as they finished, so bring the two of an
    opening together, the one in which Bobby moves first in front."""
    openings: dict[str, list] = {}
    for text in re.split(r"\n(?=\[Event )", path.read_text(encoding="utf-8")):
        tags = dict(re.findall(r'^\[(\w+) "(.*?)"\]$', text, re.M))
        body = re.sub(r"\{[^}]*\}|\d+\.+", " ", text[text.rindex("]\n") + 2:])
        words = body.split()[:-1]
        white = tags["White"] == "candidate"
        score = {"1-0": 1.0, "0-1": 0.0, "1/2-1/2": 0.5}[tags["Result"]]
        board, moves = Board(tags["FEN"]), []
        for w in words:
            m = uci(board, w)
            moves.append(m)
            if board.san(m) != w:
                raise ValueError(f"{w} was read as {m}")
        openings.setdefault(tags["FEN"], []).append((white, score if white else 1 - score, moves))
    for n, (fen, games) in enumerate(openings.items()):
        for g in sorted(games, key=lambda g: g[0] != (fen.split()[1] == "w")):
            yield n, fen, *g


def ending(fen: str, moves: list[str], score: float) -> str:
    board = Board(fen)
    for m in moves:
        board.push(m)
    if not board.can_move():
        return ENDS["checkmate" if board.in_check(board.white) else "stalemate"]
    rule = board.drawn()
    return ENDS[rule] if rule and score == 0.5 else "d" if score == 0.5 else "a"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    index = {"per": PER_FILE, "matches": {}}
    size = 0
    for x in report.verification(report.load()):
        eid = x["id"]
        source = lab.PGN / f"{eid}.jsonl"
        games = list(from_lines(source) if source.exists() else from_pgn(lab.PGN / f"{eid}.pgn"))
        w, l, d = (sum(g[3] == s for g in games) for s in (1, 0, 0.5))
        penta = [0] * 5
        for a, b in zip(games[::2], games[1::2]):
            if a[:2] != b[:2] or a[2] == b[2]:
                sys.exit(f"{eid}: opening {a[0] + 1} was not played with both colors")
            penta[int(2 * (a[3] + b[3]))] += 1
        if [w, l, d] != x["wld"] or penta != x["penta"]:
            sys.exit(f"{eid}: the games give {[w, l, d]} and {penta}, the record says {x['wld']} and {x['penta']}")
        lines, log = [], ""
        for n, fen, white, score, moves in games:
            if n * 3 == len(lines):
                lines.append(fen)
            result = {1: "1", 0: "0", 0.5: "="}[score]
            lines.append(("W" if white else "B") + result + ending(fen, moves, score) + "".join(map(pack, moves)))
            letter = {1: "w", 0: "l", 0.5: "d"}[score]
            log += letter.upper() if white else letter
        index["matches"][eid] = log
        for part in range(0, len(lines), 3 * PER_FILE):
            text = "\n".join(lines[part:part + 3 * PER_FILE]) + "\n"
            (OUT / f"{eid}-{part // (3 * PER_FILE)}.txt").write_text(text, encoding="ascii", newline="\n")
            size += len(text)
        print(f"{eid:18} {len(games):5} games, {sum(len(g[4]) for g in games) / len(games):.0f} plies on average", flush=True)
    (OUT / "index.json").write_text(json.dumps(index, separators=(",", ":")) + "\n", encoding="ascii", newline="\n")
    print(f"{size / 1e6:.2f} MB of moves")


if __name__ == "__main__":
    main()
