#!/usr/bin/env python3
"""Write the games of matches with a node clock as PGN.

    python research/pgn.py V1-ultrabullet V2-bullet
    python research/pgn.py --all          # every match whose id starts with V

lab.py saves such games to work/pgn/ID.jsonl with their moves in the notation of the engines. The
PGN files are written next to them, with the names, versions and conditions of the match.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import lab
from board import Board

def title(engine: dict) -> str:
    if engine["name"] in ("sf-dev", "sf19"):
        return "Stockfish " + {"sf-dev": "dev " + engine["commit"][:8], "sf19": "19"}[engine["name"]]
    return f"Bobby {engine['commit'][:8]}"


def write_match(eid: str) -> pathlib.Path:
    x = lab.load_json(lab.experiment_path(eid))
    names = title(x["candidate"]), title(x["reference"])
    out = lab.PGN / f"{eid}.pgn"
    with open(lab.PGN / f"{eid}.jsonl", encoding="utf-8") as games, open(out, "w", encoding="utf-8", newline="\n") as f:
        for n, line in enumerate(games):
            g = json.loads(line)
            board = Board(g["fen"])
            candidate_white = g["candidate_first"] == board.white
            score = g["score"] if candidate_white else 1 - g["score"]
            result = {1: "1-0", 0: "0-1", 0.5: "1/2-1/2"}[score]
            text: list[str] = []
            for i, m in enumerate(g["moves"].split()):
                if board.white:
                    text.append(f"{board.number}.")
                elif i == 0:
                    text.append(f"{board.number}...")
                text.append(board.san(m))
            over = board.drawn() or not board.can_move()
            tags = {"Event": f"{eid}, clock in nodes, 1,000 per millisecond", "Site": "?", "Date": x["created"][:10].replace("-", "."),
                    "Round": f"{n // 2 + 1}.{n % 2 + 1}", "White": names[not candidate_white], "Black": names[candidate_white],
                    "Result": result, "SetUp": "1", "FEN": g["fen"], "TimeControl": x["limit"],
                    "Termination": "normal" if over else "adjudication"}
            if x.get("variant") == "fischerandom":
                tags["Variant"] = "Chess960"
            f.write("".join(f'[{k} "{v}"]\n' for k, v in tags.items()) + "\n")
            row = ""
            for word in [*text, result]:
                if len(row) + len(word) > 98:
                    f.write(row.rstrip() + "\n")
                    row = ""
                row += word + " "
            f.write(row.rstrip() + "\n\n")
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("ids", nargs="*")
    p.add_argument("--all", action="store_true", help="every match whose id starts with V")
    a = p.parse_args()
    ids = [q.stem for q in sorted(lab.PGN.glob("V*.jsonl"))] if a.all else a.ids
    if not ids:
        sys.exit("Name at least one match, or use --all")
    for eid in ids:
        print(write_match(eid).relative_to(lab.ROOT).as_posix())


if __name__ == "__main__":
    main()
