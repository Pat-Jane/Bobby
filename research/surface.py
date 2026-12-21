#!/usr/bin/env python3
"""Tune many directions at once with a Bayesian model of all games and Thompson sampling.

SPSA forgets each game after one small step. With few games it is better to keep them all: this
tool fits one model, the Elo of a setting, to every pair played so far, also in earlier runs. A
direction is a set of constants that move together by an amount t, and its Elo is b*t + c*t*t.
Directions add up. The file has one per line, with the range of t, the size of effect to expect
at t = 1, and what t = 1 does:

    optimum -0.3 1.4 12: tmOptimum+=400
    margins -1   1.5 4:  rfpBase-=7 rfpCap-=13

For every pair, each side draws the b and c of all directions from the current uncertainty and
plays the setting that would be best if they were true. Games therefore go where the optimum may
still be, and every game informs every direction. Every fourth pair has the unchanged engine on
one side, which ties the scale to it.

    python research/surface.py run J1 --engine bobby-tune --space research/features/J1.txt \\
        --clock 1+0.01 --also S1,S2 --pairs 2500
    python research/surface.py show J1

The result is an estimate from the games that chose the setting, so it is too high on average.
A gain counts only after a match on other openings (`lab.py match`). Needs numpy.
"""
from __future__ import annotations

import argparse
import math
import pathlib
import queue
import random
import re
import threading
import time

import numpy as np

import lab
import spsa

NOISE = 127.5  # standard deviation of the result of one pair, in Elo
SLOPE = 1600 / math.log(10)  # Elo per unit of score near 50%


def read_space(path: str) -> dict[str, dict]:
    out, seen = {}, set()
    for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if line:
            head, rest = line.split(":")
            name, lo, hi, size = head.split()
            change = {k: float(s + v) for k, s, v in
                      (re.fullmatch(r"(\w+)([+-])=([\d.]+)", q).groups() for q in rest.split())}
            assert not seen & set(change), f"{name}: a constant can belong to one direction only"
            seen |= set(change)
            out[name] = {"lo": float(lo), "hi": float(hi), "size": float(size), "change": change}
    return out


def setting(t: dict, x: list[float], ranges: dict) -> dict[str, int]:
    """The constants that belong to amounts of all directions."""
    values = dict(t["base"])
    for d, amount in zip(t["space"].values(), x):
        for k, v in d["change"].items():
            values[k] += v * amount
    return {k: min(max(round(v), ranges[k][0]), ranges[k][1]) for k, v in values.items()}


class Surface:
    """Bayesian regression of pair results on t and t*t of every direction."""

    def __init__(self, space: dict):
        self.lo = np.array([d["lo"] for d in space.values()])
        self.hi = np.array([d["hi"] for d in space.values()])
        size = np.array([d["size"] for d in space.values()])
        self.k = len(size)
        # Upstream's values are good ones, so an effect is expected to bend down on both sides
        center = np.concatenate([np.zeros(self.k), -size / 2])
        self.p = np.diag(np.concatenate([size, size * 0.75]) ** -2.0)
        self.q = self.p @ center
        self.ready = False

    @staticmethod
    def terms(x) -> np.ndarray:
        x = np.asarray(x, dtype=float)
        return np.concatenate([x, x * x])

    def add(self, a, b, score: float, weight: float = 1.0) -> None:
        """score: points of side a from two games."""
        v = self.terms(a) - self.terms(b)
        w = weight / NOISE ** 2
        self.p += w * np.outer(v, v)
        self.q += w * (score / 2 - 0.5) * SLOPE * v
        self.ready = False

    def solve(self) -> None:
        self.cov = np.linalg.inv(self.p)
        self.mean = self.cov @ self.q
        self.root = np.linalg.cholesky(self.cov)
        self.ready = True

    def draw(self, rng: random.Random) -> np.ndarray:
        if not self.ready:
            self.solve()
        return self.mean + self.root @ np.array([rng.gauss(0, 1) for _ in self.mean])

    def error(self, x) -> float:
        """Standard deviation of the Elo of x against the unchanged engine."""
        v = self.terms(x)
        return math.sqrt(v @ self.cov @ v)

    def value(self, coef: np.ndarray, x) -> float:
        return float(coef @ self.terms(x))

    def best(self, coef: np.ndarray) -> np.ndarray:
        """The highest point of a surface inside the ranges, for each direction on its own."""
        b, c = coef[:self.k], coef[self.k:]
        inner = np.clip(np.where(c < 0, -b / (2 * np.where(c < 0, c, -1)), 0), self.lo, self.hi)
        points = np.stack([self.lo, self.hi, np.zeros(self.k), inner])
        return points[np.argmax(b * points + c * points ** 2, axis=0), np.arange(self.k)]


def project(values: dict[str, float], space: dict, upstream: dict) -> list[float]:
    """The amounts of all directions in a setting of another run."""
    out = []
    for d in space.values():
        t = [(values.get(k, upstream[k]) - upstream[k]) / v for k, v in d["change"].items()]
        out.append(sum(t) / len(t))
    return out


def earlier(ids: str, space: dict, upstream: dict) -> list[tuple]:
    """Pairs of earlier screens and surfaces as (amounts, amounts, half points)."""
    out = []
    for name in filter(None, ids.split(",")):
        name, _, weight = name.partition("*")
        t = lab.load_json(spsa.TUNING / f"{name}.json")
        ranges = {k: (-10 ** 9, 10 ** 9) for k in t["base"]}
        if t["kind"] == "screen":
            features = list(t["features"].values())
            for mask, score in t["results"]:
                sides = [project(spsa.combine(t["base"], [f for i, f in enumerate(features) if m >> i & 1], ranges), space, upstream)
                         for m in (mask, ~mask)]
                out.append((*sides, score, float(weight or 1)))
        else:
            for a, b, score in t["results"]:
                out.append((*(project(setting(t, x, ranges), space, upstream) for x in (a, b)), score, float(weight or 1)))
    return out


def load_surface(t: dict) -> Surface:
    s = Surface(t["space"])
    for a, b, score, weight in earlier(t["also"], t["space"], t["base"]):
        s.add(a, b, score / 2, weight)
    for a, b, score in t["results"]:
        s.add(a, b, score / 2)
    s.solve()
    return s


def run(a: argparse.Namespace) -> None:
    path = spsa.TUNING / f"{a.id}.json"
    if path.exists():
        t = lab.load_json(path)
        print(f"resuming {a.id} at pair {len(t['results'])}")
        t["pairs"] = max(t["pairs"], a.pairs)
    else:
        known, space = spsa.options(a.engine), read_space(a.space)
        base = {n: p[0] for n, p in known.items()}
        for d in space.values():
            assert set(d["change"]) <= set(known), set(d["change"]) - set(known)
        t = {"id": a.id, "kind": "surface", "title": a.title, "engine": lab.engine_info(a.engine), "nodes": a.nodes,
             "clock": a.clock, "pairs": a.pairs, "book": "screen", "opening_offset": a.offset, "created": lab.now(),
             "hardware": lab.hardware(), "options": dict(q.split("=") for q in filter(None, a.options.split(","))),
             "also": a.also, "base": base, "space": space, "results": []}
    lines, limit = lab.opening_file(t["book"])[0].read_text(encoding="utf-8").splitlines(), spsa.parse_limit(t)
    ranges = {n: p[1:] for n, p in spsa.options(t["engine"]["name"]).items()}
    surface, lock, stop, errors = load_surface(t), threading.Lock(), threading.Event(), queue.Queue()
    started, t0 = len(t["results"]), time.time()
    counter = [started]

    def worker(seed: int) -> None:
        rng = random.Random(f"{t['id']}-{started}-{seed}")
        first, second = spsa.new_engine(t), spsa.new_engine(t)
        try:
            while not stop.is_set():
                with lock:
                    k = counter[0]
                    counter[0] += 1
                    if k >= t["pairs"]:
                        return
                    x = [[round(float(v), 3) for v in surface.best(surface.draw(rng))] for _ in range(2)]
                if k % 4 == 0:
                    x[1] = [0.0] * surface.k
                for engine, v in zip((first, second), x):
                    engine.set({f"shallow_{n}": q for n, q in setting(t, v, ranges).items()})
                fen = lines[(t["opening_offset"] + k) % len(lines)]
                s = spsa.play_game(first, second, fen, limit) + 1 - spsa.play_game(second, first, fen, limit)
                with lock:
                    t["results"].append([*x, round(2 * s)])
                    surface.add(*x, s)
        except Exception as e:  # noqa: BLE001 - reported by the main thread
            errors.put(e)
            stop.set()
        finally:
            first.close()
            second.close()

    threads = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(a.workers)]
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
        th.join(60)
    lab.save_json(path, t)
    print(f"{(len(t['results']) - started) / max(1, time.time() - t0) * 7200:.0f} games/h")
    show(a)
    if not errors.empty():
        raise errors.get()


def show(a: argparse.Namespace) -> None:
    t = lab.load_json(spsa.TUNING / f"{a.id}.json")
    s = load_surface(t)
    x = s.best(s.mean)
    direct = [(q[0], q[2] / 4) for q in t["results"] if not any(q[1])]
    print(f"{t['id']}: {len(t['results'])} pairs at {spsa.limit_text(t)}"
          + (f", and {t['also']}" if t["also"] else ""))
    print(f"best setting {s.value(s.mean, x):+.1f} +/- {1.96 * s.error(x):.1f} Elo against the unchanged engine, by the model")
    if len(direct) > 20:
        m = sum(q[1] for q in direct) / len(direct)
        print(f"settings tried against the unchanged engine so far: {(m - 0.5) * SLOPE:+.1f} +/- "
              f"{1.96 * NOISE / math.sqrt(len(direct)):.1f} Elo in {len(direct)} pairs")
    print(f"  {'':10s} {'t':>6s} {'Elo':>6s} {'error':>6s}   Elo by t")
    rows = []
    for i, (name, d) in enumerate(t["space"].items()):
        alone = np.zeros(s.k)
        alone[i] = x[i]
        curve = []
        for q in np.linspace(d["lo"], d["hi"], 5):
            u = np.zeros(s.k)
            u[i] = q
            curve.append(f"{q:.1f}:{s.value(s.mean, u):+.1f}")
        rows.append((s.value(s.mean, alone), f"  {name:10s} {x[i]:6.2f} {s.value(s.mean, alone):+6.1f} {1.96 * s.error(alone):6.1f}   "
                     + "  ".join(curve)))
    for _, line in sorted(rows, reverse=True):
        print(line)
    known = spsa.options(t["engine"]["name"])
    values = setting(t, [float(v) for v in x], {n: p[1:] for n, p in known.items()})
    print("setting: " + ",".join(f"shallow_{k}={v}" for k, v in values.items() if v != known[k][0]))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("run", "show"))
    ap.add_argument("id")
    ap.add_argument("--engine", default="bobby-tune")
    ap.add_argument("--title", default="Response surface")
    ap.add_argument("--space", default="")
    ap.add_argument("--also", default="", help="earlier runs to learn from, e.g. S1*0.7,S2")
    ap.add_argument("--options", default="", help="UCI options for both sides, e.g. 'Move Overhead=1'")
    ap.add_argument("--nodes", type=int, default=12000)
    ap.add_argument("--clock", default="", help="for example 1+0.01, counted in nodes")
    ap.add_argument("--pairs", type=int, default=2500)
    ap.add_argument("--workers", type=int, default=7)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--minutes", type=float, default=0)
    a = ap.parse_args()
    {"run": run, "show": show}[a.cmd](a)


if __name__ == "__main__":
    main()
