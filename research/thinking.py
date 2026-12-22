#!/usr/bin/env python3
"""Where does thinking longer pay?

After every iteration of a search the time management decides whether to go on. It should do so where the
next doubling of the time gains the most. This tool measures that gain. An engine follows the games of a
match, searches every position three times as long as usual and prints what its time management knows
after every iteration. Where the best move changes on the way, a judge with many more nodes compares the
moves. What the later move is worth more than the earlier one, as a share of a point, is what the time
between them has bought.

    python research/lab.py build sf-think --ref 358d1948 --patch research/patches/thinking.patch
    python research/thinking.py collect --games O1 --sides 400

The result is a file in work/thinking with one line of JSON for every side of a game. A single position
says little, but thousands show how the gain depends on the score, on the stability of the best move and
on everything else that is known at that moment. The judge is the same kind of engine, so it agrees with
the longer search too often. That inflates the gain, about equally everywhere.

What helps in recorded searches need not help in games: the rule found with this data did not (M2).
"""
from __future__ import annotations

import argparse
import json
import re
import threading
import time

import lab
import spsa

FOLDER = lab.WORK / "thinking"
FIELDS = ("depth", "nodes", "move", "cp", "falling", "reduction", "instability", "effort", "stable", "changes",
          "share", "before", "static", "legal")  # what the patched engine prints after an iteration


class Thinker(spsa.Engine):
    def think(self, position: str, nodes: int) -> tuple[list[list], str]:
        """Search, and return a row for every iteration and the reply that the engine expects to its move."""
        self.send(position)
        self.send(f"go nodes {nodes}")
        self.p.stdin.flush()
        rows, reply = [], ""
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("engine process ended unexpectedly")
            if line.startswith("info string think"):
                f = line.split()[3:]
                rows.append([int(f[0]), int(f[1]), f[2], int(f[3]), *map(float, f[4:8]), int(f[8]), float(f[9]), *map(int, f[10:14])])
            elif line.startswith("bestmove"):
                m = re.search(r" ponder (\w+)", line)
                return rows, m[1] if m else reply

    def judge(self, position: str, moves: list[str], nodes: int) -> dict[str, float]:
        """Expected score of each move for the side to move."""
        self.new_game()
        self.set({"MultiPV": len(moves), "UCI_ShowWDL": "true"})
        self.send(position)
        self.send(f"go nodes {nodes * len(moves)} searchmoves {' '.join(moves)}")
        self.p.stdin.flush()
        out, depth = {}, {}
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("engine process ended unexpectedly")
            if line.startswith("bestmove"):
                return out
            m = re.search(r" depth (\d+) .* wdl (\d+) (\d+) \d+ .* pv (\w+)", line)
            if m and "bound" not in line:
                out[m[4]], depth[m[4]] = (int(m[2]) + int(m[3]) / 2) / 1000, int(m[1])


def collect(a: argparse.Namespace) -> None:
    games = [(fen, g) for fen, pair in lab.load_json(lab.WORK / "clock" / f"{a.games}.json").items() for g in pair]
    FOLDER.mkdir(parents=True, exist_ok=True)
    path = FOLDER / f"{a.id}.jsonl"
    done = {tuple(json.loads(line)["key"]) for line in open(path, encoding="utf-8")} if path.exists() else set()
    step = max(1, 2 * len(games) // a.sides)
    todo = [(k, s) for k in range(0, len(games), max(1, step // 2)) for s in (0, 1)][:a.sides]
    todo = [x for x in todo if x not in done]
    lock, errors, out = threading.Lock(), [], open(path, "a", encoding="utf-8")

    def work() -> None:
        e, j = Thinker(a.engine), Thinker(a.judge, 32)
        try:
            while True:
                with lock:
                    if not todo or errors:
                        return
                    key = todo.pop(0)
                fen, moves = games[key[0]][0], games[key[0]][1]["moves"].split()
                e.new_game()
                rows, expected = [], ""
                for i in range(key[1], len(moves), 2):
                    position = f"position fen {fen}" + (" moves " + " ".join(moves[:i]) if i else "")
                    iterations, reply = e.think(position, 3 * a.nodes)
                    seen = list(dict.fromkeys(r[2] for r in iterations if r[1] >= a.nodes * 0.4))
                    worth = j.judge(position, seen, a.judge_nodes) if len(seen) > 1 else {}
                    rows.append({"ply": i, "expected": bool(i > 1 and moves[i - 1] == expected), "iterations": iterations, "worth": worth})
                    expected = reply
                with lock:
                    out.write(json.dumps({"key": key, "fen": fen, "positions": rows}) + "\n")
                    out.flush()
        except Exception as x:  # noqa: BLE001 - raised again below
            errors.append(x)
        finally:
            e.close()
            j.close()

    threads, t0 = [threading.Thread(target=work, daemon=True) for _ in range(a.workers)], time.time()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if errors:
        raise errors[0]
    print(f"{len(open(path, encoding='utf-8').readlines())} sides of games in {path.name}, {time.time() - t0:.0f} s")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect", help="search the positions of a match and judge the moves")
    c.add_argument("--id", default="searches")
    c.add_argument("--games", default="O1", help="a run of odds.py")
    c.add_argument("--sides", type=int, default=400, help="how many sides of games to follow")
    c.add_argument("--nodes", type=int, default=20000, help="the usual length of a search")
    c.add_argument("--judge-nodes", type=int, default=400_000, help="nodes of the judge for each move")
    c.add_argument("--engine", default="sf-think")
    c.add_argument("--judge", default="sf-dev")
    c.add_argument("--workers", type=int, default=2)
    a = p.parse_args()
    collect(a)


if __name__ == "__main__":
    main()
