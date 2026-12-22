#!/usr/bin/env python3
"""What is more time worth at each stage of the game, and at each score?

A time plan has to know. If a doubling of the time is worth the same for every move, the best plan
spends in proportion to the chance that the game is still going on. If early moves are worth more,
they should get more than that. A match between two plans mixes everything together and needs
thousands of games for every pair of plans. This tool measures the values themselves.

One engine plays itself at a fixed number of nodes per move. For every pair of games and every
stage of the game a coin decides which side gets more nodes, by the square root of --ratio, and the
other side gets fewer by the same factor. Both colours are played with the same choice. All pairs
inform all stages, so the price does not grow with their number.

With --by score the classes are not stages but the distance from an even score, in centipawns. Every
engine goes by the score of its own last search, as its time management could.

    python research/worth.py run W1 --engine sf-dev --nodes 20000 --pairs 4000
    python research/worth.py run W2 --engine sf-dev --nodes 20000 --pairs 4000 --by score
    python research/worth.py show W1

Progress is saved, and the same command continues an interrupted run.
"""
from __future__ import annotations

import argparse
import math
import queue
import random
import threading
import time

import lab
import spsa

CLASSES = {"move": (1, 11, 21, 31, 41, 56),  # first move of each stage, counted from the end of the opening
           "score": (0, 25, 60, 100, 150, 250)}  # smallest distance from an even score, in centipawns


def stage(x: int, starts: list[int]) -> int:
    return sum(x >= s for s in starts) - 1


def run(a: argparse.Namespace) -> None:
    path = spsa.TUNING / f"{a.id}.json"
    if path.exists():
        t = lab.load_json(path)
        print(f"resuming {a.id} at pair {len(t['results'])}")
        t["pairs"] = max(t["pairs"], a.pairs)
    else:
        t = {"id": a.id, "kind": "worth", "title": a.title, "engine": lab.engine_info(a.engine), "nodes": a.nodes,
             "ratio": a.ratio, "by": a.by, "stages": list(CLASSES[a.by]), "pairs": a.pairs, "book": "screen", "opening_offset": a.offset,
             "created": lab.now(), "hardware": lab.hardware(), "results": []}
    lines = lab.opening_file(t["book"])[0].read_text(encoding="utf-8").splitlines()
    up = math.sqrt(t["ratio"])
    lock, stop, errors = threading.Lock(), threading.Event(), queue.Queue()
    started, t0 = len(t["results"]), time.time()
    counter = [started]

    def worker() -> None:
        first, second = spsa.new_engine(t), spsa.new_engine(t)
        try:
            while not stop.is_set():
                with lock:
                    k = counter[0]
                    counter[0] += 1
                if k >= t["pairs"]:
                    return
                mask = random.Random(f"{t['id']}-{k}").getrandbits(len(t["stages"]))

                seen: list[str] = []  # the class of every move in the game, by score

                def nodes(engine: spsa.Engine, move: int) -> int:
                    x = move
                    if t.get("by") == "score":
                        x = -1 if engine.score is None else abs(engine.score)
                        seen.append("-" if x < 0 else str(stage(x, t["stages"])))
                        if x < 0:  # the first move, nothing to go by
                            return t["nodes"]
                    more = (mask >> stage(x, t["stages"]) & 1) == (engine is first)
                    return round(t["nodes"] * (up if more else 1 / up))

                fen = lines[(t["opening_offset"] + k) % len(lines)]
                score, lengths = 0.0, []
                for flip in (False, True):
                    moves: list[str] = []
                    seen.clear()
                    s = spsa.play_game(*((second, first) if flip else (first, second)), fen, nodes, moves)
                    score += 1 - s if flip else s
                    lengths.append("".join(seen) if seen else len(moves))
                with lock:
                    t["results"].append([mask, round(2 * score), *lengths])
        except Exception as e:  # noqa: BLE001 - reported by the main thread
            errors.put(e)
            stop.set()
        finally:
            first.close()
            second.close()

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(a.workers)]
    for th in threads:
        th.start()
    saved = time.time()
    try:
        while any(th.is_alive() for th in threads):
            time.sleep(1)
            if a.minutes and (time.time() - t0) / 60 > a.minutes:
                stop.set()
            if time.time() - saved > 30:
                saved = time.time()
                with lock:
                    t["updated"] = lab.now()
                    lab.save_json(path, t)
    except KeyboardInterrupt:
        stop.set()
    for th in threads:
        th.join(120)
    lab.save_json(path, t)
    print(f"{(len(t['results']) - started) / max(1, time.time() - t0) * 7200:.0f} games/h")
    show(t)
    if not errors.empty():
        raise errors.get()


def worth(t: dict) -> list[dict]:
    """For every stage: how much doubling its time gains per game and per move played, in percent of a point."""
    r, starts = t["results"], t["stages"]
    n, doublings = len(r), math.log2(t["ratio"])
    var = sum((q / 4 - 0.5) ** 2 for _, q, *_ in r) / n
    out = []
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else 10_000
        gain = sum((1 if m >> i & 1 else -1) * (q / 4 - 0.5) for m, q, *_ in r) / n / doublings
        error = 1.96 * math.sqrt(var / n) / doublings
        if t.get("by") == "score":
            played = sum(l.count(str(i)) for _, _, *ls in r for l in ls) / (4 * n)
        else:
            played = sum(max(0, min(l / 2, end - 1) - start + 1) for _, _, *ls in r for l in ls) / (2 * n)
        out.append({"from": start, "to": end - 1, "gain": 100 * gain, "error": 100 * error, "played": played,
                    "each": 100 * gain / max(played, 1e-9), "each_error": 100 * error / max(played, 1e-9)})
    return out


def show(t: dict) -> None:
    rows = worth(t)
    print(f"{t['id']}: {len(t['results'])} pairs of games at {t['nodes']} nodes per move, {t['ratio']:g} times as many for one side")
    print(f" {'score' if t.get('by') == 'score' else 'moves':8s} doubling them gains   played  gain per move, in % of a point")
    for w in rows:
        name = f"{w['from']}-{w['to']}" if w["to"] < 9000 else f"{w['from']}-"
        print(f" {name:8s} {w['gain']:+6.2f} +/- {w['error']:.2f}% {w['played']:10.1f} {w['each']:10.3f} +/- {w['each_error']:.3f}")
    total, error = sum(w["gain"] for w in rows), math.sqrt(sum(w["error"] ** 2 for w in rows))
    print(f" all      {total:+6.2f} +/- {error:.2f}%, about {400 * math.log10((50 + total) / (50 - total)):+.0f} Elo for twice the nodes")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("id")
    r.add_argument("--title", default="", help="short question for the experiment tables")
    r.add_argument("--engine", default="sf-dev")
    r.add_argument("--nodes", type=int, default=20000)
    r.add_argument("--ratio", type=float, default=3.0, help="nodes of the favoured side divided by those of the other")
    r.add_argument("--by", default="move", choices=list(CLASSES), help="what the classes of moves are")
    r.add_argument("--pairs", type=int, default=4000)
    r.add_argument("--offset", type=int, default=340_000, help="first opening of the screen book to use")
    r.add_argument("--workers", type=int, default=5)
    r.add_argument("--minutes", type=float)
    sub.add_parser("show").add_argument("id")
    a = p.parse_args()
    if a.cmd == "run":
        run(a)
    else:
        show(lab.load_json(spsa.TUNING / f"{a.id}.json"))


if __name__ == "__main__":
    main()
