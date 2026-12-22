#!/usr/bin/env python3
"""Where in a game does each side give ground?

    python research/phases.py V1-ultrabullet [--nodes 4000] [--games 3000] [--jobs 2]

A judge, by default the upstream engine, looks at every position of a recorded match from the last
to the first and says what score White can expect. The drop from one position to the next is what
the move between them gave away. Averaged over thousands of moves this shows in which part of the
game one engine plays better than the other, for example because it spent its time differently.

The judge is as strong as the players, so single verdicts mean little. Its errors hit both sides
alike and cancel out in the comparison. Verdicts are kept in work/phases/ and used again.
"""
import argparse
import json
import math
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import lab

FOLDER = lab.ROOT / "work" / "phases"
BUCKET = 10  # moves


class Judge:
    def __init__(self, name: str, nodes: int):
        self.nodes = nodes
        self.p = subprocess.Popen([str(lab.ENGINES / f"{name}{lab.EXE}")], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  text=True, encoding="utf-8", errors="replace", bufsize=1, **lab.LOW_PRIORITY)
        self.p.stdin.write("setoption name Hash value 16\nsetoption name UCI_ShowWDL value true\n")

    def expected(self, position: str, white_to_move: bool) -> float | None:
        """Expected score for White, or None if the game is over here."""
        self.p.stdin.write(f"position {position}\ngo nodes {self.nodes}\n")
        self.p.stdin.flush()
        wdl = None
        for line in self.p.stdout:
            m = re.search(r" wdl (\d+) (\d+) (\d+)", line)
            if m and " upperbound" not in line and " lowerbound" not in line:
                wdl = tuple(map(int, m.groups()))
            if line.startswith("bestmove"):
                if "(none)" in line or wdl is None:
                    return None
                score = (wdl[0] + wdl[1] / 2) / 1000
                return score if white_to_move else 1 - score
        raise RuntimeError("the judge stopped")

    def game(self, g: dict) -> list[float | None]:
        moves = g["moves"].split()
        white = g["fen"].split()[1] == "w"
        self.p.stdin.write("ucinewgame\n")
        out = [self.expected(f"fen {g['fen']}" + (" moves " + " ".join(moves[:i]) if i else ""), white == (i % 2 == 0))
               for i in range(len(moves), -1, -1)]
        return [None if x is None else round(x, 4) for x in reversed(out)]


def judge(eid: str, games: list[dict], name: str, nodes: int, jobs: int) -> dict[int, list]:
    FOLDER.mkdir(parents=True, exist_ok=True)
    path = FOLDER / f"{eid}-{name}-{nodes}.jsonl"
    known = {}
    if path.exists():
        known = {x["game"]: x["scores"] for x in map(json.loads, path.read_text(encoding="utf-8").splitlines())}
    todo = [i for i in range(len(games)) if i not in known]
    lock = threading.Lock()

    def work(_: int) -> None:
        engine = Judge(name, nodes)
        while True:
            with lock:
                if not todo:
                    break
                i = todo.pop(0)
            scores = engine.game(games[i])
            with lock:
                known[i] = scores
                with open(path, "a", encoding="utf-8", newline="\n") as f:
                    f.write(json.dumps({"game": i, "scores": scores}) + "\n")
                if len(known) % 250 == 0:
                    print(f"{len(known):,} of {len(games):,} games judged", flush=True)
        engine.p.kill()

    with ThreadPoolExecutor(jobs) as pool:
        list(pool.map(work, range(jobs)))
    return known


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("id")
    p.add_argument("--judge", default="sf-dev")
    p.add_argument("--nodes", type=int, default=4000)
    p.add_argument("--games", type=int, default=3000)
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    record = lab.load_json(lab.experiment_path(a.id))
    with open(lab.PGN / f"{a.id}.jsonl", encoding="utf-8") as f:
        games = [json.loads(line) for line in f][:a.games]
    known = judge(a.id, games, a.judge, a.nodes, a.jobs)

    # Loss per game and bucket, for both sides. The two games of an opening form one observation.
    buckets = 9
    pairs: dict[int, list] = {}
    for i, g in enumerate(games):
        scores = list(known[i])
        candidate_white = g["candidate_first"] == (g["fen"].split()[1] == "w")
        white = g["fen"].split()[1] == "w"
        row = pairs.setdefault(i // 2, [[0.0, 0.0, 0, 0] for _ in range(buckets)])
        final = g["score"] if candidate_white else 1 - g["score"]  # of White
        for ply in range(len(scores) - 1):
            before, after = scores[ply], scores[ply + 1]
            if after is None:
                after = final
            if before is None:
                continue
            mover_white = white == (ply % 2 == 0)
            loss = (before - after) if mover_white else (after - before)
            b = min(ply // 2 // BUCKET, buckets - 1)
            side = 0 if mover_white == candidate_white else 1
            row[b][side] += loss
            row[b][2 + side] += 1
    n = len(pairs)
    print(f"\nScore given away per game, in percent of a point, {2 * n:,} games of {a.id}")
    print(f"{'moves':>8} {record['candidate']['name']:>12} {record['reference']['name']:>12} {'difference':>18} {'moves counted':>14}")
    total = [0.0] * n
    for b in range(buckets):
        d = [(r[b][1] - r[b][0]) / 2 for r in pairs.values()]
        total = [t + x for t, x in zip(total, d)]
        mean = sum(d) / n
        se = math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1) / n)
        c, r = (sum(x[b][k] for x in pairs.values()) / (2 * n) for k in (0, 1))
        count = sum(x[b][2] + x[b][3] for x in pairs.values())
        label = f"{b * BUCKET + 1}-{(b + 1) * BUCKET}" if b < buckets - 1 else f"{b * BUCKET + 1}+"
        print(f"{label:>8} {100 * c:12.2f} {100 * r:12.2f} {100 * mean:+10.2f} +/- {196 * se:4.2f} {count:14,}")
    mean = sum(total) / n
    se = math.sqrt(sum((x - mean) ** 2 for x in total) / (n - 1) / n)
    print(f"{'all':>8} {'':12} {'':12} {100 * mean:+10.2f} +/- {196 * se:4.2f}")
    score = sum(g["score"] for g in games) / len(games)
    print(f"The match itself: {100 * (score - 0.5):+.2f} percent of a point per game")


if __name__ == "__main__":
    sys.exit(main())
