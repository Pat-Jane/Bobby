#!/usr/bin/env python3
"""Follow the constants of the search back through upstream's tuning commits.

Upstream tunes its search at very long time controls (60+0.6 on 8 threads) and says so in the
commit messages, sometimes together with a measured loss at 10+0.1. Every such commit is therefore
a direction from "good for short searches" to "good for long ones", paid for with hundreds of
thousands of Fishtest games. This script traces each constant of the present source to its value
before every tune, so that single tunes can be taken back for short searches only.

    python research/lineage.py table               # what every tune did to today's constants
    python research/lineage.py engine bobby-lineage  # tuning build with all of them as UCI options
    python research/lineage.py features            # the same as features for `spsa.py screen`
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import shutil
import sys

import lab

FILES = ("src/search.cpp",)
UPSTREAM = "358d1948"  # the commit that Bobby is based on
TUNES = {  # commit: name of the feature that takes it back
    "7a41728a": "back2611", "ebcea3ef": "back2607", "a12dc6cc": "back2605", "add17326": "back2603",
    "e6d04b4e": "back2602", "d9fd5165": "back2511", "7fe46b5a": "back2508", "90c83c38": "back2507",
    "94e6c049": "back2504", "5c617e57": "back2502b", "67573218": "back2502a", "93edf7a7": "back2501",
}
TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])\'|0x[0-9a-fA-F\']+|\d[\d\']*(?:\.\d+)?|[A-Za-z_]\w*'
                   r'|<<=|>>=|::|->|[-+*/%&|=!<>]=|&&|\|\||<<|>>|\+\+|--|\S')

# Constants whose unit changed in a tune: statement as it reads today, value before the tune in today's unit
UNITS = {
    ("a12dc6cc", "return (702*beta+322*eval)/1024;"): {702: 683, 322: 341, 1024: None},
    ("a12dc6cc", "478*bestValue+546*beta)/1024;"): {478: 512, 546: 512, 1024: None},
    ("a12dc6cc", "482*bestValue+542*beta)/1024;"): {482: 512, 542: 512, 1024: None},
    ("e6d04b4e", "ss->statScore*429/4096;"): {429: 425, 4096: None},
    ("e6d04b4e", "scaledBonus*286/16384);"): {286: 203, 16384: None},
    ("e6d04b4e", "*720/1024;"): {720: 768, 1024: None},
    ("add17326", "captHist*33/1024;"): {33: 37, 1024: None},
    ("add17326", "(bestMove?12:19)/128"): {12: 12.8, 19: 16},
    ("ebcea3ef", "ss->statScore=(2236*mainHistory"): {2236: 2048},
    ("7a41728a", "ttData.value-(947*depth+970*"): {947: 944, 970: 1056},
    ("e6d04b4e", "r+=r*268/(256*depth+286);"): {286: 256},
}
# doubleMargin -= ttMoveHistory * a / b became * a / 32768; {6, 203} was paired with {5, ...} by the diff
FIXED = {
    "383*ttMoveHistory/32768": {"d9fd5165": (236, 230), "e6d04b4e": (230, 250), "add17326": (250, 255),
                                "a12dc6cc": (255, 301), "ebcea3ef": (301, 337), "7a41728a": (337, 383)},
    "2,345}": {"d9fd5165": (648, 683)},
    "3,151}": {"d9fd5165": (288, 312)},
    "4,257}": {"d9fd5165": (576, 582)},
    "1,511}": {"d9fd5165": (1157, 1133)},
    "6,203}": {"d9fd5165": (441, 474), "e6d04b4e": None, "add17326": None, "a12dc6cc": None, "ebcea3ef": None},
}


class Token(str):
    start = end = 0
    parameter = ""  # set for ap.name, which stands for a number


def is_number(t: str) -> bool:
    return (t[0].isdigit() and not t.startswith("0x")) or bool(getattr(t, "parameter", ""))


def statements(src: str) -> list[list[Token]]:
    blank = re.sub(r"//[^\n]*|/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m[0]), src, flags=re.S)
    tokens = []
    for m in TOKEN.finditer(blank):
        t = Token(m[0])
        t.start, t.end = m.span()
        if len(tokens) > 1 and tokens[-1] == "." and tokens[-2] == "ap":  # one parameter, one token
            t.parameter, t.start = m[0], tokens[-2].start
            del tokens[-2:]
            if len(tokens) > 1 and tokens[-1] == "." and tokens[-2] == "w":  # w.ap.name, outside of the worker
                t.start = tokens[-2].start
                del tokens[-2:]
        tokens.append(t)
    out, cur = [], []
    for t in tokens:
        cur.append(t)
        if t in (";", "{", "}"):
            out.append(cur)
            cur = []
    return out + [cur] if cur else out


def shape(tokens: list[Token]) -> tuple[str, ...]:
    return tuple("#" if is_number(t) else str(t) for t in tokens)


def align(old: list, new: list) -> dict[tuple[int, int], tuple[int, int]]:
    """Map every number of `new`, as (statement, token), to the number of `old` it came from."""
    out = {}
    matcher = difflib.SequenceMatcher(None, [shape(s) for s in old], [shape(s) for s in new], autojunk=False)
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                out.update({(j, k): (i, k) for k, t in enumerate(new[j]) if is_number(t)})
        elif op == "replace":
            a = [(i, k) for i in range(i1, i2) for k in range(len(old[i]))]
            b = [(j, k) for j in range(j1, j2) for k in range(len(new[j]))]
            sa, sb = (["#" if is_number(s[i][k]) else str(s[i][k]) for i, k in p] for s, p in ((old, a), (new, b)))
            for x, y, n in difflib.SequenceMatcher(None, sa, sb, autojunk=False).get_matching_blocks():
                if n >= 4:
                    out.update({b[y + d]: a[x + d] for d in range(n) if sb[y + d] == "#"})
    return out


def show(ref: str, path: str) -> str:
    return lab.git("show", f"{ref}:{path}")


def trace() -> list[dict]:
    """Every constant of the source that a tune changed: where it is, its value and what each tune did."""
    rows = []
    for path in FILES:
        head, mine = statements(show(UPSTREAM, path)), statements((lab.ROOT / path).read_text(encoding="utf-8"))
        here = {q: p for p, q in align(head, mine).items()}
        found: dict[tuple[int, int], dict] = {}
        for tune in TUNES:
            old, new = statements(show(tune + "^", path)), statements(show(tune, path))
            before, after = align(old, new), align(new, head)
            for at, p in after.items():
                if p in before:
                    i, k = before[p]
                    a, b = float(old[i][k].replace("'", "")), float(new[p[0]][p[1]].replace("'", ""))
                    if a != b:
                        found.setdefault(at, {})[tune] = (a, b)
        # A tune that moved a power of two moved a denominator: the rest of its statement is in another unit
        powers = {str(1 << n) for n in range(7, 20)}
        rescaled = {(i, tune) for (i, k), c in found.items() for tune, v in c.items()
                    if head[i][k] in powers and "/" in head[i][max(0, k - 2):k]}
        for (i, k), changes in found.items():
            text, now = "".join(head[i]), head[i][k]
            known = {tune for (tune, part) in UNITS if part in text} | {tune for part in FIXED if part in text for tune in FIXED[part]}
            changes = {c: v for c, v in changes.items() if (i, c) not in rescaled or c in known}
            if "." in now or "divisor=" in text:  # time management has its own parameters; the other is a compile time table
                continue
            now = int(now.replace("'", ""))
            for (tune, part), values in UNITS.items():
                if part.replace(" ", "") in text and now in values and tune in changes:
                    changes[tune] = values[now] and (values[now], {2236: 2252, 478: 467, 546: 557, 482: 481, 542: 543, 702: 716,
                                                                   322: 308, 429: 454, 286: 222, 720: 778, 33: 34, 12: 12,
                                                                   19: 17, 947: 947, 970: 970}.get(now, now))
            for part, values in FIXED.items():
                if part in text and now == int(re.search(r"(\d+)\}?(?:\*|$)", part)[1]):
                    changes.update(values)
            if part_of := [p for p in FIXED if p in text and "ttMoveHistory" in p and now == 32768]:
                changes = dict.fromkeys(part_of)
            changes = {c: v for c, v in changes.items() if v and (abs(now) < 16 or (0.6 < v[0] / v[1] < 1.7 and v[1]))}
            if changes and (i, k) in here:
                j, m = here[i, k]
                t = mine[j][m]
                minus = k and head[i][k - 1] == "-" and not (m and mine[j][m - 1] == "-")  # the sign is part of the parameter
                if minus:
                    now, changes = -now, {c: (-a, -b) for c, (a, b) in changes.items()}
                rows.append({"file": path, "start": t.start, "end": t.end, "parameter": t.parameter, "now": now, "changes": changes,
                             "text": "".join(mine[j][max(0, m - 9):m]) + "[" + t + "]" + "".join(mine[j][m + 1:m + 5])})
    rows.sort(key=lambda r: r["start"])
    used: set[str] = set()  # a parameter that the source reads twice counts once
    rows = [r for r in rows if not r["parameter"] or not (r["parameter"] in used or used.add(r["parameter"]))]
    count = 0
    for r in rows:
        if not r["parameter"]:
            count += 1
            r["parameter"] = f"c{count:03d}"
            r["literal"] = True
    return rows


def step(now: int, old: float, new: float) -> float:
    """What taking a change back means for today's value: small numbers move by difference, others in proportion."""
    return old - new if abs(now) < 16 else now * (old / new - 1)


def instrument(name: str) -> None:
    """Copy the source, turn every traced literal into a UCI option and build the result."""
    tree = lab.WORK / "lineage" / name
    if tree.exists():
        shutil.rmtree(tree)
    for part in ("src", "scripts"):
        shutil.copytree(lab.ROOT / part, tree / part, ignore=shutil.ignore_patterns("*.o", "*.exe", "*.gcda", "*.prof*"))
    rows = [r for r in trace() if r.get("literal")]
    for path in FILES:
        src = (tree / path).read_text(encoding="utf-8")
        for r in sorted((r for r in rows if r["file"] == path), key=lambda r: -r["start"]):
            src = src[:r["start"]] + f"Adaptive::shallow_{r['parameter']}" + src[r["end"]:]
        for a, b in (("constexpr int nonPawnWeight", "const int nonPawnWeight"), ("constexpr int CMHCMultipliers", "const int CMHCMultipliers"),
                     ("static constexpr std::array<ConthistBonus", "const std::array<ConthistBonus")):
            assert src.count(a) == 1, a
            src = src.replace(a, b)
        (tree / path).write_text(src, encoding="utf-8", newline="\n")
    header, tune = tree / "src" / "adaptive.h", tree / "src" / "tune.cpp"
    text = header.read_text(encoding="utf-8")
    mark = "extern int  ShallowEnd, DeepStart;"
    assert text.count(mark) == 1
    header.write_text(text.replace(mark, mark + "\n" + "\n".join(f"extern int shallow_{r['parameter']};" for r in rows)),
                      encoding="utf-8", newline="\n")
    text = tune.read_text(encoding="utf-8")
    mark = "[[maybe_unused]] const int registered = [] {"
    assert text.count(mark) == 1 and text.count("bool Enabled    = true;") == 1
    adds = "\n".join(f'    Tune::add("(range, shallow_{r["parameter"]})", SetRange({low(r)}, {high(r)}), shallow_{r["parameter"]});' for r in rows)
    text = text.replace(mark, mark + "\n" + adds)
    text = text.replace("bool Enabled    = true;", "bool Enabled    = true;\n" + "\n".join(f"int shallow_{r['parameter']} = {r['now']};" for r in rows))
    tune.write_text(text, encoding="utf-8", newline="\n")
    print(f"{len(rows)} literals became options")
    lab.build(name, None, "clang", None, 6, defines="-DBOBBY_TUNE", tree=tree)


def low(r: dict) -> int:
    return min(r["now"] // 5, r["now"] - 12) if r["now"] > 15 else -8


def high(r: dict) -> int:
    return max(r["now"] * 3, 24)


def features(rows: list[dict]) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {n: {} for n in TUNES.values()}
    for r in rows:
        for tune, (old, new) in r["changes"].items():
            d = step(r["now"], old, new)
            if round(d, 1):
                out[TUNES[tune]][r["parameter"]] = round(d, 1)
    for f in out.values():  # upstream subtracts 3188 from what already includes 958; ttPvLmr is the difference
        if "ttPvPrune" in f:
            f["ttPvLmr"] = round(f.get("ttPvLmr", 0) - f["ttPvPrune"], 1)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("table", "engine", "features", "json"))
    ap.add_argument("name", nargs="?", default="bobby-lineage")
    a = ap.parse_args()
    if a.cmd == "engine":
        return instrument(a.name)
    rows = trace()
    if a.cmd == "json":
        return print(json.dumps(rows, indent=1))
    if a.cmd == "features":
        for name, values in features(rows).items():
            print(f"{name}: " + " ".join(f"{p}{'+' if d > 0 else '-'}={abs(d):g}" for p, d in values.items()))
        return None
    for r in rows:
        total = sum(step(r["now"], *v) for v in r["changes"].values())
        print(f"{r['parameter']:14s}{r['now']:8d} {total:+9.1f}  "
              + " ".join(f"{TUNES[c][4:]}:{v[0]:g}>{v[1]:g}" for c, v in r["changes"].items()) + f"  | {r['text'][-70:]}")
    print(len(rows), "constants")


if __name__ == "__main__":
    sys.exit(main())
