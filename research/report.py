#!/usr/bin/env python3
"""Turn experiment records into the tables and charts of the website and the documents.

Every figure comes from a file in research/experiments or research/tuning. Text between
`<!-- name:start -->` and `<!-- name:end -->` markers is replaced; everything else is left alone.

    python research/lab.py report
"""
from __future__ import annotations

import html
import json
import pathlib
import re

import lab

ROOT = lab.ROOT
TUNING = ROOT / "research" / "tuning"
CHARTS = ROOT / "site" / "assets" / "charts"
MINUS = "\u2212"


def signed(x: float, digits: int = 1) -> str:
    s = f"{abs(x):.{digits}f}"
    return s if float(s) == 0 else ("+" if x > 0 else MINUS) + s


def grouped(n: int) -> str:
    return f"{n:,}"


def load() -> list[dict]:
    """Every finished experiment, plus the screening and tuning runs that have been given a title."""
    out = [lab.load_json(p) | {"file": f"experiments/{p.name}"} for p in sorted(lab.EXPERIMENTS.glob("*.json"))]
    out = [x for x in out if x.get("status") != "running"]
    for p in sorted(TUNING.glob("*.json")):
        t = lab.load_json(p)
        if t.get("kind") == "worth" and len(t["results"]) < t["pairs"]:
            continue  # still running
        if t.get("title"):
            pairs = t["pairs"] if t.get("kind") == "odds" else len(t["results"]) if "results" in t else t["k"]
            out.append({"id": t["id"], "kind": t.get("kind", "spsa"), "title": t["title"], "file": f"tuning/{p.name}",
                        "limit": odds_text(t) if t.get("kind") == "odds" else t.get("clock") or f"nodes={t['nodes']}",
                        "node_clock": bool(t.get("clock") or t.get("limits")),
                        "games": 2 * pairs,
                        "decision": "completed", "created": t["created"], "verdict": t.get("verdict"),
                        "result_text": t.get("result_text") or run_text(t)})
    return sorted(out, key=lambda x: (x["created"], x["id"]))


def odds_text(t: dict) -> str:
    return " against ".join("fixed times" if x.startswith("as:") else x for x in t["limits"])


def run_text(t: dict) -> str:
    import spsa
    if t.get("kind") == "odds":
        return f"{signed(t['elo'])} \u00b1 {t['ci95']:.1f} Elo" + ("" if "as:" in "".join(t["limits"]) else f", expected {signed(t['predicted'])}")
    if t.get("kind") == "surface":
        return f"{len(t['space'])} directions"
    if t.get("kind") == "worth":
        import worth
        first, *_, last = worth.worth(t)
        return f"twice the time for a move: {first['each']:.2f}% of a point early, {last['each']:.2f}% late"
    if t.get("kind") != "screen":
        return f"{len(t['params'])} values moved"
    rows, error = spsa.feature_effects(t)
    return f"{sum(e > error for e, _ in rows)} of {len(rows)} gain, {sum(e < -error for e, _ in rows)} lose"


def stats(x: dict) -> dict:
    return lab.penta_stats(x["penta"])


def likelihood(p: float) -> str:
    """A rounded 100% or 0% would claim a certainty no match can give."""
    return ">99.9%" if p > 0.9994 else "<0.1%" if p < 0.0006 else f"{100 * p:.1f}%"


def reference(x: dict) -> str:
    """Name of the opponent. Builds that are told both clocks have "-bc" at the end of theirs."""
    return x["reference"]["name"].removesuffix("-bc") if x.get("both_clocks") else x["reference"]["name"]


def opponent(x: dict) -> str:
    return NAMES.get(reference(x), reference(x))


def condition(x: dict) -> str:
    limit = x["limit"]
    if limit.startswith("nodes="):
        return grouped(int(limit[6:])) + " nodes"
    if x.get("nodes_per_ms"):
        return f"{limit}, {x['nodes_per_ms']} nodes per ms"
    return limit + (" in nodes" if x.get("node_clock") else " real clock")


def setup(x: dict) -> str:
    """What else a match differs in: Chess960 or the number of threads."""
    threads = f"{x['threads']} thread" + ("s" if x["threads"] > 1 else "")
    if x["variant"] == "standard":
        return threads
    return "Chess960" + (f", {threads}" if x["threads"] > 1 else "")


def seconds(x: dict) -> float:
    """Usual estimate of how long a side has for a game, to sort by."""
    base, _, inc = x["limit"].partition("+")
    return float(base) + 40 * float(inc or 0)


def verification(xs: list[dict]) -> list[dict]:
    """Finished matches of a release against Stockfish, by opponent and length. Their ids start with V.
    A match that is still running is left out: its length was fixed so that nobody can stop at a good moment.
    So is one that led to a change of the engine, because it did not measure the released one. BENCHMARKS.md
    has to mention those in its text."""
    rows = [x for x in xs if x["id"].startswith("V") and x["kind"] == "match" and x["status"] == "done"
            and x.get("decision") != "rejected"]
    return sorted(rows, key=lambda x: (reference(x) != "sf-dev", x["variant"] != "standard", x["threads"], seconds(x), not x.get("node_clock")))


def joined(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def sentence(rows: list[dict], short: bool = False) -> str:
    """The results in words, for the top of the documents. The short one leaves out matches under other
    conditions, and belongs right above the chart that shows them."""
    out, unsettled = [], []
    for name, who in (("sf-dev", "the Stockfish version it is based on"), ("sf19", "Stockfish 19")):
        told = [x for x in rows if reference(x) == name]
        plain = lambda x: x.get("node_clock") and x["threads"] == 1 and x["variant"] == "standard"
        main, other = [x for x in told if plain(x)], [x for x in told if not plain(x)]
        if main:
            out.append(f"Against {who}, Bobby scored " + joined([f"{result_text(x)} at {x['limit']}" for x in main])
                       + f", in {grouped(sum(stats(x)['games'] for x in main))} games.")
        if other and not short:
            words = {2: "two", 4: "four", 8: "eight"}
            what = lambda x: joined([w for w in (
                "" if x.get("node_clock") else "with a real clock",
                "" if x["threads"] == 1 else f"with {words.get(x['threads'], x['threads'])} threads",
                "" if x["variant"] == "standard" else "in Chess960") if w])
            text = joined([f"{result_text(x)} {what(x)} at {x['limit']}" for x in other])
            out.append(f"Other matches gave {text}, in {grouped(sum(stats(x)['games'] for x in other))} games.")
            unsettled += [what(x) for x in other if abs(stats(x)["elo"]) < stats(x)["ci95"]]
        unsettled = [f"at {x['limit']}" for x in main if abs(stats(x)["elo"]) < stats(x)["ci95"]] + unsettled
    if unsettled:
        out.append(f"The match{'es' * (len(unsettled) > 1)} {joined(unsettled)} did not settle which engine is stronger.")
    return " ".join(out)


# --------------------------------------------------------------------------- head to head

COUNT = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}


def special(x: dict) -> str:
    """What sets a match apart from the plain ones: one thread, a clock in nodes, the version Bobby is based on."""
    return ("Chess960" if x["variant"] != "standard" else f"{COUNT[x['threads']]} threads" if x["threads"] > 1
            else "real clock" if not x.get("node_clock") else opponent(x))


def told(x: dict) -> str:
    s = stats(x)
    how = {"Chess960": " in Chess960", "real clock": " with a real clock"}.get(special(x), f" with {special(x)}" if x["threads"] > 1 else "")
    verdict = ("too close to say who is stronger" if abs(s["elo"]) < s["ci95"] else f"{'Bobby' if s['elo'] > 0 else opponent(x)} is ahead")
    return f"{grouped(s['games'])} games at {x['limit']}{how} against {opponent(x)}. {together(result_text(x))}: {verdict}."


def versus_html(rows: list[dict]) -> str:
    games = grouped(sum(stats(x)["games"] for x in rows))
    return (f'<p class="sub">{COUNT[len(rows)].capitalize()} matches, {games} games, and all of them are here. Each opening was played '
            "twice, with colours swapped. Every character below is one game: pick any to replay it next to its twin.</p>")


def tally_html(x: dict) -> str:
    """The first match, as it stands before the page's script takes over."""
    w, l, d = x["wld"]
    cell = lambda key, n, text: f'<div><dt>{text}</dt><dd data-count="{key}">{grouped(n)}</dd></div>'
    return (f'<dl>{cell("w", w, "won")}{cell("d", d, "drawn")}{cell("l", l, "won")}</dl>\n'
            f'<div class="block"><canvas data-games role="img" aria-label="{told(x)}"></canvas></div>\n<p class="told" data-told-here>{told(x)}</p>')


def matches_html(rows: list[dict]) -> str:
    out = ['<div class="matches" data-matches role="tablist" aria-label="Matches">']
    for i, x in enumerate(rows):
        s, (w, l, d) = stats(x), x["wld"]
        bar = "".join(f'<i style="flex-grow:{n}"></i>' for n in (w, d, l))
        out.append(f'<button type="button" role="tab" aria-selected="{str(i == 0).lower()}" data-match="{x["id"]}" data-told="{told(x)}">'
                   f'<b>{x["limit"]}</b><span>{special(x)}</span><u aria-hidden="true">{bar}</u>'
                   f'<em><b>{signed(s["elo"])}</b> \u00b1 {s["ci95"]:.1f}</em></button>')
    return "\n".join(out + ["</div>"])


TARGETS = (5, 10, 25, 50, 100)


def reached(rows: list[dict]) -> float:
    """What a target is compared with: the lower end of the interval at 10+0.1 on one thread."""
    return max((stats(x)["elo"] - stats(x)["ci95"] for x in rows if reference(x) == "sf-dev"
                and x["limit"] == "10+0.1" and x["threads"] == 1 and x["variant"] == "standard"), default=float("-inf"))


def targets_html(rows: list[dict]) -> str:
    low = reached(rows)
    return '<ol class="ladder">' + "".join(
        f'<li{" class=met" if low > t else ""}><b>+{t}</b>{"met" if low > t else "open"}</li>' for t in TARGETS) + "</ol>"


# --------------------------------------------------------------------------- chart

def axis(rows: list[dict]) -> tuple[int, list[int]]:
    """Symmetric range wide enough for every interval, with round ticks."""
    need = max((abs(s["elo"]) + s["ci95"] for s in map(stats, rows)), default=10)
    for top, step in ((10, 5), (20, 10), (30, 10), (40, 20), (60, 20), (100, 50), (200, 100)):
        if need <= top:
            break
    return top, list(range(-top, top + 1, step))


def elo_html(rows: list[dict]) -> str:
    top, ticks = axis(rows)
    pos = lambda v: 50 + 50 * max(-top, min(top, v)) / top
    out = ['<figure class="chart elo" aria-label="Elo difference by time control">',
           '<div class="scale" aria-hidden="true"><div></div><div class="track">'
           + "".join(f'<span style="left:{pos(t):.2f}%">{signed(t, 0)}</span>' for t in ticks) + "</div><div></div></div>"]
    group = None
    for x in rows:
        s = stats(x)
        if opponent(x) != group:
            group = opponent(x)
            out.append(f'<p class="against">against <b>{group}</b></p>')
        w, l, d = x["wld"]
        lo, hi = s["elo"] - s["ci95"], s["elo"] + s["ci95"]
        tip = f"{grouped(s['games'])} games: {grouped(w)} won, {grouped(d)} drawn, {grouped(l)} lost"
        grid = "".join(f'<u style="left:{pos(t):.2f}%"{" class=zero" if t == 0 else ""}></u>' for t in ticks)
        out.append(f'<div class="row" tabindex="0"><div class="name"><b>{condition(x)}</b><span>{setup(x)}</span></div>'
                   f'<div class="track">{grid}<i class="ci" style="left:{pos(lo):.2f}%;width:{pos(hi) - pos(lo):.2f}%"></i>'
                   f'<i class="pt" style="left:{pos(s["elo"]):.2f}%"></i><em>{tip}</em></div>'
                   f'<div class="val"><b>{signed(s["elo"])}</b> \u00b1 {s["ci95"]:.1f}</div></div>')
    out.append("<figcaption>Elo difference with its 95% interval. Right of the centre line, Bobby scored more."
               "</figcaption></figure>")
    return "\n".join(out)


def elo_svg(rows: list[dict], dark: bool) -> str:
    """The same chart as a still image for the README, in one of two grounds."""
    ink, dim, faint, line = (("#f2f0ea", "#a19f99", "#6f6d68", "#2b2b28") if dark
                             else ("#0c0c0b", "#5b5a56", "#8b8983", "#d3d1ca"))
    top, ticks = axis(rows)
    left, right, width, step = 250, 700, 860, 38
    X = lambda v: (left + right) / 2 + (right - left) / 2 * max(-top, min(top, v)) / top
    y, body, group = 34, [], None
    for x in rows:
        if opponent(x) != group:
            group = opponent(x)
            y += 26 if body else 12
            body.append(f'<text x="0" y="{y + 4}" fill="{faint}">against {group}</text>')
            y += 34
        s = stats(x)
        lo, hi = X(s["elo"] - s["ci95"]), X(s["elo"] + s["ci95"])
        body.append(f'<text x="0" y="{y + 4}" fill="{ink}" font-weight="500">{condition(x)}</text>'
                    f'<text x="150" y="{y + 4}" fill="{faint}">{setup(x)}</text>'
                    f'<path d="M{lo:.1f} {y}H{hi:.1f}" stroke="{dim}" stroke-width="2"/>'
                    f'<circle cx="{X(s["elo"]):.1f}" cy="{y}" r="5" fill="{ink}"/>'
                    f'<text x="{width}" y="{y + 4}" text-anchor="end" fill="{dim}"><tspan fill="{ink}" font-weight="500">'
                    f'{signed(s["elo"])}</tspan> \u00b1 {s["ci95"]:.1f}</text>')
        y += step
    bottom = y - step + 22
    grid = "".join(f'<path d="M{X(t):.1f} 26V{bottom}" stroke="{faint if t == 0 else line}"/>'
                   f'<text x="{X(t):.1f}" y="14" text-anchor="middle" fill="{faint}">{signed(t, 0)}</text>' for t in ticks)
    desc = "; ".join(f"{condition(x)}, {setup(x)}, against {opponent(x)}: {signed(stats(x)['elo'])} "
                     f"plus or minus {stats(x)['ci95']:.1f}" for x in rows)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {bottom + 8}" width="{width}" '
            f'role="img" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="13">'
            f"<title>Elo difference of Bobby</title><desc>{html.escape(desc)}</desc>{grid}{''.join(body)}</svg>\n")


# --------------------------------------------------------------------------- tables

def table_html(rows: list[dict]) -> str:
    out = ['<div class="scroll"><table class="results"><thead><tr><th>Time control</th><th>Against</th><th class="n">Games</th>'
           '<th class="n">Won</th><th class="n">Drawn</th><th class="n">Lost</th><th class="n">Score</th>'
           '<th class="n">Elo, 95%</th><th class="n">Superiority</th></tr></thead><tbody>']
    for x in rows:
        s, (w, l, d) = stats(x), x["wld"]
        cond = condition(x) + (f", {setup(x)}" if setup(x) != "1 thread" else "")
        other = "" if reference(x) == "sf-dev" else ' class="other"'  # phones show the opponent only there
        out.append(f'<tr{other}><td class="m"><b>{cond}</b></td><td>{opponent(x)}</td><td class="n">{grouped(s["games"])}</td>'
                   f'<td class="n">{grouped(w)}</td><td class="n">{grouped(d)}</td><td class="n">{grouped(l)}</td>'
                   f'<td class="n">{100 * s["score"]:.1f}%</td><td class="n"><b>{signed(s["elo"])}</b>\u00a0\u00b1\u00a0{s["ci95"]:.1f}</td>'
                   f'<td class="n">{html.escape(likelihood(s["los"]))}</td></tr>')
    return "\n".join(out + ["</tbody></table></div>"])


def table_md(rows: list[dict]) -> str:
    out = ["| Time control | Threads | Against | Games | Won | Drawn | Lost | Elo, 95% interval | Likelihood of superiority |",
           "| :-- | --: | :-- | --: | --: | --: | --: | --: | --: |"]
    for x in rows:
        s, (w, l, d) = stats(x), x["wld"]
        out.append(f"| {condition(x)}{'' if x['variant'] == 'standard' else ', Chess960'} | {x['threads']} | {opponent(x)} | {grouped(s['games'])} | {grouped(w)} | {grouped(d)} "
                   f"| {grouped(l)} | **{signed(s['elo'])}** \u00b1 {s['ci95']:.1f} | {likelihood(s['los'])} |")
    return "\n".join(out)


def result_text(x: dict) -> str:
    if x["kind"] in ("match", "sprt"):
        s = stats(x)
        return f"{signed(s['elo'])} \u00b1 {s['ci95']:.1f} Elo" if s["pairs"] else "not started"
    return x.get("result_text", "")


def together(text: str) -> str:
    """Keeps a value, its error and its unit on one line."""
    return text.replace(" \u00b1 ", "\u00a0\u00b1\u00a0").replace(" Elo", "\u00a0Elo")


def decision_text(x: dict) -> str:
    return (x.get("verdict") or {"accepted": "kept", "rejected": "dropped", "inconclusive": "undecided",
                                 "completed": "measured", None: "running"}.get(x.get("decision"), str(x.get("decision"))))


def games_text(x: dict) -> str:
    n = 2 * sum(x["penta"]) if "penta" in x else x.get("games", 0)
    return grouped(n) if n else ""


def research_html(xs: list[dict]) -> str:
    out = ['<div class="scroll"><table class="log"><thead><tr><th>Experiment</th><th>Question</th><th>Conditions</th>'
           '<th class="n">Games</th><th class="n">Result</th><th class="n">Outcome</th></tr></thead><tbody>']
    for x in xs:
        link = f"https://github.com/__OWNER__/Bobby/blob/main/research/{x['file']}"
        out.append(f'<tr><td class="m"><a href="{link}">{x["id"].split("-")[0]}</a></td>'
                   f'<td><b>{html.escape(x.get("title") or x["id"])}</b></td><td class="m">{condition(x) if x.get("limit") else ""}</td>'
                   f'<td class="n">{games_text(x)}</td><td class="n">{together(result_text(x))}</td><td class="n">{decision_text(x)}</td></tr>')
    return "\n".join(out + ["</tbody></table></div>"])


def research_md(xs: list[dict]) -> str:
    out = ["| Id | Question | Conditions | Games | Result | Outcome |", "| :-- | :-- | :-- | --: | --: | :-- |"]
    for x in xs:
        out.append(f"| [{x['id'].split('-')[0]}](research/{x['file']}) | {x.get('title') or x['id']} "
                   f"| {condition(x) if x.get('limit') else ''} | {games_text(x)} | {result_text(x)} | {decision_text(x)} |")
    return "\n".join(out)


def speed_rows(xs: list[dict]) -> dict | None:
    runs = [x for x in xs if x["kind"] == "speed"]
    return runs[-1] if runs else None


NAMES = {"bobby": "Bobby", "sf-dev": "Stockfish dev", "sf19": "Stockfish 19"}


def speed_html(x: dict) -> str:
    peak = max(e["median_nps"] for e in x["engines"].values())
    out = ['<h3 class="sect">Nodes per second</h3><figure class="chart bars" aria-label="Nodes per second">']
    for name, e in x["engines"].items():
        rel = "" if name == x["base"] else f'{signed(100 * e["vs_base"], 1)}% \u00b1 {100 * e["ci95"]:.1f}'
        out.append(f'<div class="row"><div class="name"><b>{NAMES.get(name, name)}</b></div>'
                   f'<div class="track"><i style="width:{100 * e["median_nps"] / peak:.2f}%"></i></div>'
                   f'<div class="val"><b>{e["median_nps"] / 1e6:.2f}M</b> {rel}</div></div>')
    out.append(f"<figcaption>Median nodes per second of processor time on one thread, from {x['rounds']} alternating runs of the "
               "built-in bench with 100,000 nodes for each position. "
               f"Percentages are against {NAMES.get(x['base'], x['base'])}.</figcaption></figure>")
    return "\n".join(out)


def speed_md(x: dict) -> str:
    out = ["| Engine | Nodes per second, median | Difference |", "| :-- | --: | --: |"]
    for name, e in x["engines"].items():
        rel = "reference" if name == x["base"] else f"{signed(100 * e['vs_base'], 1)}% \u00b1 {100 * e['ci95']:.1f}"
        out.append(f"| {NAMES.get(name, name)} | {e['median_nps'] / 1e6:.2f} million | {rel} |")
    return "\n".join(out)


# --------------------------------------------------------------------------- output

def fill(path: pathlib.Path, parts: dict[str, str]) -> None:
    if not path.exists():
        return
    text = old = path.read_text(encoding="utf-8")
    for name, body in parts.items():
        text = re.sub(rf"(<!-- {name}:start -->).*?(<!-- {name}:end -->)",
                      lambda m: m.group(1) + "\n" + body + "\n" + m.group(2), text, flags=re.S)
    if text != old:
        path.write_text(text, encoding="utf-8", newline="\n")
        print("updated", path.relative_to(ROOT).as_posix())


def version() -> str:
    return re.search(r'string_view version = "(.*?)"', (ROOT / "src" / "misc.cpp").read_text(encoding="utf-8"))[1]


def main() -> None:
    xs = load()
    v, speed = verification(xs), speed_rows(xs)
    owner = lab.owner()
    put = lambda s: s.replace("__OWNER__", owner)
    if v:
        CHARTS.mkdir(parents=True, exist_ok=True)
        for dark in (True, False):
            (CHARTS / f"elo-{'dark' if dark else 'light'}.svg").write_text(elo_svg(v, dark), encoding="utf-8", newline="\n")
    fill(ROOT / "site" / "index.html", {
        "benchmarks": put((elo_html(v) + "\n" + table_html(v) if v else "")
                          + ("\n" + speed_html(speed) if speed else "")),
        "research": put(research_html(xs)),
        "summary": f'<p class="sub">{html.escape(together(sentence(v, short=True)))}</p>',
        "targets": targets_html(v),
        **({"versus": versus_html(v), "tally": tally_html(v[0]), "matches": matches_html(v)} if v else {}),
    })
    for doc in ("README.md", "BENCHMARKS.md", "RESEARCH.md", f"docs/releases/{version()}.md"):
        fill(ROOT / doc, {"results": table_md(v), "speed": speed_md(speed) if speed else "", "experiments": research_md(xs),
                          "summary": sentence(v)})
    print(f"{len(xs)} experiments, {sum(int(games_text(x).replace(',', '') or 0) for x in xs):,} games on record")


if __name__ == "__main__":
    main()
