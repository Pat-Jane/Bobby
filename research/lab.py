#!/usr/bin/env python3
"""Bobby research lab: build engines, play matches, run SPRT and SPSA, keep records.

Only the Python standard library is used. Everything a run produces that is worth
keeping goes to research/experiments/*.json (tracked in git); binaries, PGN files
and logs go to work/ (not tracked).

    python research/lab.py build  sf-dev --ref 358d1948
    python research/lab.py speed  bobby sf-dev
    python research/lab.py sprt   EXP-id bobby-x bobby --nodes 20000
    python research/lab.py match  EXP-id bobby sf-dev --tc 10+0.1 --games 4000
    python research/lab.py resume            # continue the queue in research/queue.txt
    python research/lab.py report            # rebuild tables and charts from the records

Matches with a fixed number of nodes give the same result on a busy machine, so they run at
idle priority on all requested cores. Matches with a clock leave alone the cores that other
programs are using, plus one.
"""
from __future__ import annotations

import argparse
import ctypes
import datetime as dt
import hashlib
import json
import math
import os
import pathlib
import random
import re
import shlex
import shutil
import statistics
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
# A second checkout can share the engines, books and games of the first through this variable
WORK = pathlib.Path(os.environ.get("BOBBY_WORK") or ROOT / "work")
ENGINES = WORK / "engines"
SRC = WORK / "src"
NETS = WORK / "nets"
BOOKS = WORK / "books"
PGN = WORK / "pgn"
LOGS = WORK / "logs"
EXPERIMENTS = ROOT / "research" / "experiments"

IS_WINDOWS = os.name == "nt"
EXE = ".exe" if IS_WINDOWS else ""

# Tests must never make the machine unpleasant to use. Child processes inherit
# a below-normal priority class on Windows.
LOW_PRIORITY = {"creationflags": 0x00004000} if IS_WINDOWS else {"preexec_fn": lambda: os.nice(10)}
IDLE_PRIORITY = {"creationflags": 0x00000040} if IS_WINDOWS else {"preexec_fn": lambda: os.nice(19)}


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git(*args: str, cwd: pathlib.Path = ROOT) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          text=True, encoding="utf-8", errors="replace").stdout.strip()


def save_json(path: pathlib.Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    for attempt in range(20):  # a virus scanner may briefly hold the target open
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.1 * (attempt + 1))
    os.replace(tmp, path)


def load_json(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- build

def msys_bash() -> pathlib.Path | None:
    p = WORK / "msys64" / "usr" / "bin" / "bash.exe"
    return p if p.exists() else None


def posix(path: pathlib.Path) -> str:
    s = str(path.resolve()).replace("\\", "/")
    return "/" + s[0].lower() + s[2:] if re.match(r"^[A-Za-z]:/", s) else s


def shell(cmd: str, comp: str, log: pathlib.Path | None = None, timeout: int = 1800):
    """Run a POSIX shell command in the toolchain environment, below normal priority but above the games."""
    env = dict(os.environ)
    if IS_WINDOWS:
        bash = msys_bash()
        if bash is None:
            sys.exit("Toolchain not found: see docs/BUILDING.md (work/msys64 is expected).")
        env.update(MSYSTEM="CLANG64" if comp == "clang" else "UCRT64", CHERE_INVOKING="1")
        argv = [str(bash), "-lc", cmd]
    else:
        argv = ["bash", "-c", cmd]
    r = subprocess.run(argv, env=env, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, **LOW_PRIORITY)
    if log:
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(r.stdout + "\n--- stderr ---\n" + r.stderr, encoding="utf-8")
    return r


def native_arch() -> str:
    if IS_WINDOWS:
        # /proc/cpuinfo under MSYS hides several AVX-512 feature bits, so ask CPUID directly.
        code = ("#include <cstdio>\nint main(){__builtin_cpu_init();"
                "bool icl=__builtin_cpu_supports(\"avx512vbmi2\")&&__builtin_cpu_supports(\"avx512vnni\")"
                "&&__builtin_cpu_supports(\"avx512bitalg\")&&__builtin_cpu_supports(\"avx512vpopcntdq\")"
                "&&__builtin_cpu_supports(\"avx512ifma\");"
                "puts(icl?\"x86-64-avx512icl\":__builtin_cpu_supports(\"avx512vnni\")?\"x86-64-vnni512\":"
                "__builtin_cpu_supports(\"bmi2\")?\"x86-64-bmi2\":\"x86-64-sse41-popcnt\");}\n")
        d = WORK / "scratch"
        d.mkdir(parents=True, exist_ok=True)
        (d / "arch.cpp").write_text(code)
        r = shell(f"cd {posix(d)} && g++ -O1 -static arch.cpp -o arch.exe && ./arch.exe", "gcc")
        return r.stdout.strip().splitlines()[-1]
    return shell(f"sh {ROOT}/scripts/get_native_properties.sh", "gcc").stdout.split()[0]


def net_name(src: pathlib.Path) -> str:
    text = (src / "evaluate.h").read_text(encoding="utf-8")
    return re.search(r'EvalFileDefaultName\s+"(nn-[0-9a-f]{12}\.nnue)"', text).group(1)


def ensure_net(src: pathlib.Path) -> str:
    name = net_name(src)
    NETS.mkdir(parents=True, exist_ok=True)
    cached, target = NETS / name, src / name
    if target.exists() and not cached.exists():
        shutil.copyfile(target, cached)
    if not target.exists():
        if cached.exists():
            shutil.copyfile(cached, target)
        else:
            r = shell(f"cd {posix(src)} && sh ../scripts/net.sh", "gcc")
            if not target.exists():
                sys.exit("Could not obtain network " + name + "\n" + r.stderr)
            shutil.copyfile(target, cached)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    if not name.startswith("nn-" + digest[:12]):
        sys.exit(f"Network {name} is corrupt")
    return name


def bench(exe: pathlib.Path, *args: str) -> tuple[int, int]:
    """Return (signature, nodes per second) of the built-in bench."""
    r = subprocess.run([str(exe), "bench", *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=900, cwd=exe.parent, **LOW_PRIORITY)
    out = r.stderr + r.stdout
    sig = re.search(r"Nodes searched\s*:\s*(\d+)", out)
    nps = re.search(r"Nodes/second\s*:\s*(\d+)", out)
    if r.returncode or not sig:
        raise RuntimeError(f"bench failed for {exe.name}: exit {r.returncode}\n{out[-800:]}")
    return int(sig.group(1)), int(nps.group(1))


def discard(folder: pathlib.Path) -> None:
    """Remove a private build copy. Windows may hold its files for a moment after a build was stopped."""
    for attempt in range(10):
        try:
            return shutil.rmtree(folder)
        except FileNotFoundError:
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(1)


def build(name: str, ref: str | None, comp: str, arch: str | None, jobs: int,
          extra: str = "", pgo: bool = True, force: bool = False, defines: str = "", tree: Path | None = None,
          patch: str | None = None) -> dict:
    """Build a commit, the working tree or, with `tree`, a generated copy of the sources."""
    arch = arch or native_arch()
    if tree:
        sha = git("rev-parse", "--short=10", "HEAD")
        dirty = hashlib.sha256(b"".join(p.read_bytes() for p in sorted((tree / "src").rglob("*.[ch]*")))).hexdigest()[:8]
    elif ref:
        tree = SRC / name
        sha = git("rev-parse", "--short=10", ref + "^{commit}")
        if not tree.exists():
            git("worktree", "add", "--detach", str(tree), sha)
        elif git("rev-parse", "--short=10", "HEAD", cwd=tree) != sha:
            git("checkout", "--detach", "-f", sha, cwd=tree)
        dirty = ""
    else:
        tree = ROOT
        sha = git("rev-parse", "--short=10", "HEAD")
        diff = git("diff", "HEAD", "--", "src")
        dirty = hashlib.sha256(diff.encode()).hexdigest()[:8] if diff else ""
    meta_path = ENGINES / f"{name}.json"
    exe = ENGINES / f"{name}{EXE}"
    source = "" if dirty else git("rev-parse", "HEAD:src", cwd=tree)  # survives rewritten commit metadata
    patch_id = f"{pathlib.Path(patch).name} {hashlib.sha256(pathlib.Path(patch).read_bytes()).hexdigest()[:8]}" if patch else ""
    key = {"commit": sha, "dirty": dirty, "compiler": comp, "arch": arch, "extra": (extra + " " + defines).strip(), "pgo": pgo,
           "patch": patch_id}
    if not force and exe.exists() and meta_path.exists():
        old = load_json(meta_path)
        if source and source == old.get("source_tree"):  # later commits that leave the engine alone do not count
            key["commit"] = old["commit"]
        if all(old.get(k, "") == v for k, v in key.items()):
            print(f"{name}: up to date ({key['commit']}{'+' + dirty if dirty else ''}, bench {old['bench']})")
            return old
    try:
        if exe.exists():
            open(exe, "r+b").close()
    except OSError:  # a running program cannot be opened for writing
        sys.exit(f"{name} is playing in a match right now. Wait for it, or build under another name.")
    # Build in a private copy so the working tree stays clean and builds never collide.
    ensure_net(tree / "src")
    obj = WORK / "build" / name
    if obj.exists():
        discard(obj)
    shutil.copytree(tree / "src", obj / "src",
                    ignore=shutil.ignore_patterns("*.o", "*.exe", "*.gcda", "*.profraw", "*.profdata"))
    shutil.copytree(tree / "scripts", obj / "scripts")
    if patch:  # git must not find the repository around the copy, or it would look for the files there
        subprocess.run(["git", "apply", "--ignore-whitespace", str(pathlib.Path(patch).resolve())], cwd=obj, check=True,
                       env={**os.environ, "GIT_CEILING_DIRECTORIES": str(obj.parent)})
    target = "profile-build" if pgo else "build"
    cc = "clang" if comp == "clang" else ("mingw" if IS_WINDOWS else "gcc")
    # The build version string is derived from git, which the private copy does not have.
    stamp = git("show", "-s", "--format=%cd", "--date=format:%Y%m%d", sha)
    env = f"CXXFLAGS='{defines}' " if defines else ""  # the Makefile keeps flags found in the environment
    cmd = (f"cd {posix(obj / 'src')} && {env}nice -n 5 make -j{jobs} {target} ARCH={arch} COMP={cc} "
           f"GIT_SHA={sha[:8]} GIT_DATE={stamp} {extra}")
    t0 = time.time()
    r = shell(cmd, comp, LOGS / f"build-{name}.log", timeout=3000)
    made = [p for p in (obj / "src").glob("*" + EXE) if p.is_file() and p.stem in ("stockfish", "bobby")]
    if r.returncode or not made:
        sys.exit(f"{name}: build failed, see work/logs/build-{name}.log\n" + (r.stderr or r.stdout)[-1500:])
    ENGINES.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(made[0], exe)
    if not IS_WINDOWS:
        exe.chmod(0o755)
    sig, nps = bench(exe)
    version = shell(("clang++" if comp == "clang" else "g++") + " --version | head -1", comp).stdout.strip()
    meta = {"name": name, **key, "source_tree": source, "bench": sig, "nps_at_build": nps, "network": net_name(obj / "src"),
            "compiler_version": version, "sha256": hashlib.sha256(exe.read_bytes()).hexdigest(),
            "built": now(), "seconds": round(time.time() - t0, 1)}
    save_json(meta_path, meta)
    shutil.rmtree(obj, ignore_errors=True)
    print(f"{name}: {sha}{'+' + dirty if dirty else ''} {comp} {arch} bench {sig} "
          f"({nps / 1e6:.3f} Mnps at build) in {meta['seconds']}s")
    return meta


# --------------------------------------------------------------------------- speed

def processor_time(exe: pathlib.Path, *args: str) -> tuple[str, float]:
    """Run an engine command. Return its output and the seconds of processor time it used."""
    if not IS_WINDOWS:
        import resource
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
    p = subprocess.Popen([str(exe), *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace", cwd=exe.parent, **LOW_PRIORITY)
    out = p.communicate(timeout=900)[0]
    if IS_WINDOWS:
        import ctypes
        from ctypes import wintypes
        t = [wintypes.FILETIME() for _ in range(4)]  # created, exited, kernel, user, in units of 100 ns
        if not ctypes.windll.kernel32.GetProcessTimes(wintypes.HANDLE(int(p._handle)), *map(ctypes.byref, t)):
            raise ctypes.WinError()
        return out, sum((x.dwHighDateTime << 32) + x.dwLowDateTime for x in t[2:]) / 1e7
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return out, after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime


def speed(names: list[str], rounds: int, bench_args: list[str], eid: str | None = None, title: str = "") -> dict:
    """Nodes per second of processor time, so that other programs have little influence. The runs
    alternate, and every engine searches the same number of nodes from each position."""
    bench_args = bench_args or ["16", "1", "100000", "default", "nodes"]
    start = {n: statistics.median(processor_time(ENGINES / f"{n}{EXE}", "compiler")[1] for _ in range(5)) for n in names}
    data: dict[str, list[int]] = {n: [] for n in names}
    for i in range(rounds):
        for n in (names if i % 2 == 0 else names[::-1]):
            out, seconds = processor_time(ENGINES / f"{n}{EXE}", "bench", *bench_args)
            nodes = int(re.search(r"Nodes searched\s*:\s*(\d+)", out)[1])
            data[n].append(int(nodes / (seconds - start[n])))
    base = data[names[-1]]
    out = {}
    for n in names:
        ratios = [a / b - 1 for a, b in zip(data[n], base)]
        m = statistics.median(ratios)
        se = statistics.stdev(ratios) / math.sqrt(len(ratios)) if len(ratios) > 1 else 0.0
        out[n] = {"median_nps": int(statistics.median(data[n])), "best_nps": max(data[n]),
                  "vs_last_median": m, "vs_last_mean": statistics.fmean(ratios), "se": se}
        print(f"{n:28s} median {statistics.median(data[n]) / 1e6:.3f} Mnps  best {max(data[n]) / 1e6:.3f}  "
              f"vs {names[-1]}: {100 * statistics.fmean(ratios):+.2f}% +/- {196 * se:.2f}%")
    if eid:
        save_json(experiment_path(eid), {
            "id": eid, "kind": "speed", "title": title or "Nodes per second against Stockfish", "status": "done",
            "decision": "completed", "base": names[-1], "rounds": rounds, "bench": bench_args, "hardware": hardware(),
            "engines": {n: {**engine_info(n), "median_nps": v["median_nps"], "vs_base": round(v["vs_last_mean"], 5),
                            "ci95": round(1.96 * v["se"], 5), "runs": data[n]} for n, v in out.items()},
            "result_text": f"{100 * out[names[0]]['vs_last_mean']:+.1f}% \u00b1 {196 * out[names[0]]['se']:.1f}",
            "created": now(), "updated": now()})
    return out


# --------------------------------------------------------------------------- statistics

def elo_from_score(x: float) -> float:
    x = min(max(x, 1e-6), 1 - 1e-6)
    return -400 * math.log10(1 / x - 1)


def score_from_elo(e: float) -> float:
    return 1 / (1 + 10 ** (-e / 400))


def penta_stats(p: list[int]) -> dict:
    """Elo, error and likelihood of superiority from pentanomial pair counts.

    p[i] counts game pairs in which the candidate scored i/2 points out of 2.
    Pairs (same opening, colours reversed) are the independent samples.
    """
    n = sum(p)
    if n == 0:
        return {"pairs": 0, "games": 0, "score": 0.5, "elo": 0.0, "ci95": float("inf"),
                "nelo": 0.0, "nelo_ci95": float("inf"), "los": 0.5}
    mean = sum(c * i / 4 for i, c in enumerate(p)) / n
    var = sum(c * (i / 4 - mean) ** 2 for i, c in enumerate(p)) / n
    se = math.sqrt(var / n) if var > 0 else 0.0
    z = (mean - 0.5) / se if se else 0.0
    # Normalised Elo: effect size per game, comparable across books and time controls.
    nelo = (mean - 0.5) / math.sqrt(2 * var) * (800 / math.log(10)) if var else 0.0
    return {"pairs": n, "games": 2 * n, "score": mean, "elo": elo_from_score(mean),
            "ci95": (elo_from_score(mean + 1.96 * se) - elo_from_score(mean - 1.96 * se)) / 2 if se else 0.0,
            "nelo": nelo, "nelo_ci95": 1.96 * (800 / math.log(10)) / math.sqrt(2 * n),
            "los": 0.5 * (1 + math.erf(z / math.sqrt(2)))}


def _mle(pdf: list[tuple[float, float]], s: float) -> list[tuple[float, float]]:
    """Distribution closest to pdf (maximum likelihood) whose mean is s."""
    lo = -1 / (max(a for a, _ in pdf) - s) + 1e-9
    hi = -1 / (min(a for a, _ in pdf) - s) - 1e-9
    f = lambda x: sum(q * (a - s) / (1 + x * (a - s)) for a, q in pdf)
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    x = (lo + hi) / 2
    return [(a, q / (1 + x * (a - s))) for a, q in pdf]


def llr(p: list[int], elo0: float, elo1: float) -> float:
    """Generalised sequential probability ratio for logistic Elo bounds."""
    n = sum(p)
    if n == 0:
        return 0.0
    reg = [max(c, 1e-3) for c in p]
    tot = sum(reg)
    pdf = [(i / 4, c / tot) for i, c in enumerate(reg)]
    p0, p1 = _mle(pdf, score_from_elo(elo0)), _mle(pdf, score_from_elo(elo1))
    return n * sum(q * math.log(b / a) for (_, q), (_, a), (_, b) in zip(pdf, p0, p1))


# --------------------------------------------------------------------------- openings

BOOK_SPLIT = {"screen": (0, 600_000), "holdout": (600_000, 900_000)}


def opening_file(book: str) -> tuple[pathlib.Path, str]:
    """Return a shuffled opening list. 'screen' and 'holdout' are disjoint parts of the same
    Fishtest book: screening and tuning never see a holdout position."""
    if book in BOOK_SPLIT:
        path = BOOKS / f"{book}.epd"
        if not path.exists():
            import random
            lines = (BOOKS / "UHO_Lichess_4852_v1.epd").read_text(encoding="utf-8").splitlines()
            random.Random(20261221).shuffle(lines)
            for name, (a, b) in BOOK_SPLIT.items():
                (BOOKS / f"{name}.epd").write_text("\n".join(lines[a:b]) + "\n", encoding="utf-8", newline="\n")
        return path, "epd"
    path = BOOKS / book
    if not path.exists():
        sys.exit(f"Opening book not found: {path}")
    if path.suffix == ".epd":
        shuffled = BOOKS / f"{path.stem}.shuffled.epd"
        if not shuffled.exists():
            import random
            lines = path.read_text(encoding="utf-8").splitlines()
            random.Random(20261221).shuffle(lines)
            shuffled.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        return shuffled, "epd"
    return path, "pgn"


_book_cache: dict[str, list[str]] = {}


def opening_chunk(book: str, start: int, count: int, tag: str) -> tuple[pathlib.Path, str, int]:
    """Write the next `count` openings to a small file so that every chunk uses fresh lines."""
    path, fmt = opening_file(book)
    if fmt == "pgn":
        return path, fmt, start
    if book not in _book_cache:
        _book_cache[book] = path.read_text(encoding="utf-8").splitlines()
    lines = _book_cache[book]
    pick = [lines[(start + i) % len(lines)] for i in range(count)]
    out = WORK / "scratch" / f"openings-{tag}.epd"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(pick) + "\n", encoding="utf-8", newline="\n")
    return out, fmt, 0


# --------------------------------------------------------------------------- machine load

class _FILETIME(ctypes.Structure):
    _fields_ = [("lo", ctypes.c_uint32), ("hi", ctypes.c_uint32)]


def busy_cores(seconds: float = 2.0) -> float:
    """Average number of cores in use right now, measured over a short window."""
    if not IS_WINDOWS:
        return os.getloadavg()[0]

    def sample() -> tuple[int, int]:
        idle, kernel, user = _FILETIME(), _FILETIME(), _FILETIME()
        ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user))
        val = lambda t: (t.hi << 32) | t.lo
        return val(idle), val(kernel) + val(user)

    i0, t0 = sample()
    time.sleep(seconds)
    i1, t1 = sample()
    return (os.cpu_count() or 1) * (1 - (i1 - i0) / max(1, t1 - t0))


def pick_concurrency(limit: int, threads: int = 1) -> int:
    """Leave the cores other programs are using, plus one spare, alone."""
    cores = os.cpu_count() or 1
    free = cores - busy_cores() - 1
    return max(1, min(limit, int(free / threads + 0.5)))


# --------------------------------------------------------------------------- matches

def fastchess() -> pathlib.Path:
    for p in (WORK / "tools").rglob("fastchess" + EXE):
        return p
    sys.exit("fastchess not found below work/tools")


PROBLEMS = {"time": r"loses on time", "illegal": r"illegal move", "disconnect": r"disconnect",
            "stall": r"stall"}


def play(a: str, b: str, *, rounds: int, limit: str, concurrency: int, book: str, start: int,
         threads: int = 1, hash_mb: int = 16, opts_a: dict | None = None, opts_b: dict | None = None,
         pgn: pathlib.Path | None = None, tag: str = "x", variant: str = "standard") -> dict:
    """Play `rounds` colour-reversed pairs and return pentanomial counts for engine a."""
    ofile, fmt, ostart = opening_chunk(book, start, rounds, tag)
    each = ["proto=uci", f"option.Threads={threads}", f"option.Hash={hash_mb}"]
    if limit.startswith("nodes="):
        each += [limit, "tc=inf"]
    else:
        each += [f"tc={limit}", "timemargin=40"]
    cmd = [str(fastchess())]
    for name, label, opts in ((a, "candidate", opts_a), (b, "reference", opts_b)):
        cmd += ["-engine", f"cmd={ENGINES / (name + EXE)}", f"name={label}"]
        cmd += [f"option.{k}={v}" for k, v in (opts or {}).items()]
    cmd += ["-each", *each, "-openings", f"file={ofile}", f"format={fmt}", "order=sequential",
            f"start={ostart + 1}", "-rounds", str(rounds), "-games", "2", "-repeat", "-recover",
            "-concurrency", str(concurrency), "-ratinginterval", "0", "-scoreinterval", "0",
            "-resign", "movecount=3", "score=600", "-draw", "movenumber=34", "movecount=8", "score=20",
            "-variant", variant, "-autosaveinterval", "0"]
    if pgn:
        pgn.parent.mkdir(parents=True, exist_ok=True)
        cmd += ["-pgnout", f"file={pgn}", "notation=san", "nodes=true"]
    cwd = WORK / "scratch" / f"run-{tag}"
    cwd.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       cwd=cwd, **(IDLE_PRIORITY if limit.startswith("nodes=") else LOW_PRIORITY))
    out = r.stdout + "\n" + r.stderr
    m = re.findall(r"Ptnml\(0-2\):\s*\[?\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)", out)
    g = re.findall(r"Wins:\s*(\d+),\s*Losses:\s*(\d+),\s*Draws:\s*(\d+)", out)
    if not m or not g:
        (LOGS / f"fastchess-{tag}.log").write_text(" ".join(cmd) + "\n" + out, encoding="utf-8")
        raise RuntimeError(f"fastchess gave no result, see work/logs/fastchess-{tag}.log\n{out[-600:]}")
    issues = {k: len(re.findall(v, out, re.I)) for k, v in PROBLEMS.items()}
    blame = {k: {"candidate": len(re.findall(r"candidate[^\n]*" + v, out, re.I)),
                 "reference": len(re.findall(r"reference[^\n]*" + v, out, re.I))}
             for k, v in PROBLEMS.items() if issues[k]}
    return {"penta": [int(x) for x in m[-1]], "wld": [int(x) for x in g[-1]], "issues": blame}


def experiment_path(eid: str) -> pathlib.Path:
    return EXPERIMENTS / f"{eid}.json"


def engine_info(name: str) -> dict:
    meta = load_json(ENGINES / f"{name}.json")
    return {k: meta.get(k, "") for k in ("name", "commit", "dirty", "source_tree", "bench", "compiler",
                                         "compiler_version", "arch", "pgo", "extra", "patch", "network", "sha256")}


def hardware() -> dict:
    name = ""
    if IS_WINDOWS:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            name = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
    return {"cpu": name, "logical_cores": os.cpu_count(), "os": sys.platform}


def summary(x: dict) -> str:
    s = penta_stats(x["penta"])
    w, l, d = x["wld"]
    t = f"{x['id']}: {s['elo']:+.2f} +/- {s['ci95']:.2f} Elo, LOS {100 * s['los']:.1f}%, " \
        f"{s['games']} games W {w} L {l} D {d}, Ptnml {x['penta']}"
    if x["kind"] == "sprt":
        t += f", LLR {llr(x['penta'], *x['bounds']):+.2f} <{x['bounds'][0]:g},{x['bounds'][1]:g}>"
    if x.get("issues"):
        t += f", issues {x['issues']}"
    return t


def run_experiment(x: dict, max_minutes: float | None = None) -> dict:
    """Play an SPRT or a fixed-length match in chunks; progress is saved after each chunk."""
    path = experiment_path(x["id"])
    t0 = time.time()
    while x["status"] == "running":
        done = sum(x["penta"])
        left = x["max_games"] // 2 - done
        # The limit counts cores. With one thread and a limit in nodes, the load does not matter. With
        # more threads it does: the others go on using the clock while the main thread waits for a core.
        games = max(1, x["concurrency"] // x["threads"])
        fixed = x["threads"] == 1 and (x["limit"].startswith("nodes=") or x.get("node_clock"))
        conc = games if fixed else pick_concurrency(games, x["threads"])
        rounds = min(left, max(conc * 2, x["chunk"] // 2))
        rounds -= rounds % conc if rounds > conc else 0
        if x.get("node_clock"):
            import spsa
            lines = opening_file(x["book"])[0].read_text(encoding="utf-8").splitlines()
            first = x["opening_offset"] + done
            r = spsa.duel(x, [lines[(first + i) % len(lines)] for i in range(rounds)], conc)
            PGN.mkdir(parents=True, exist_ok=True)
            with open(PGN / f"{x['id']}.jsonl", "a", encoding="utf-8", newline="\n") as f:
                f.writelines(json.dumps(g) + "\n" for g in r["games"])
        else:
            r = play(x["candidate"]["name"], x["reference"]["name"], rounds=rounds, limit=x["limit"],
                     concurrency=conc, book=x["book"], start=x["opening_offset"] + done,
                     threads=x["threads"], hash_mb=x["hash"], opts_a=x.get("options_candidate"),
                     opts_b=x.get("options_reference"), pgn=PGN / f"{x['id']}.pgn", tag=x["id"],
                     variant=x.get("variant", "standard"))
        x["penta"] = [i + j for i, j in zip(x["penta"], r["penta"])]
        x["wld"] = [i + j for i, j in zip(x["wld"], r["wld"])]
        for k, v in r["issues"].items():
            old = x["issues"].setdefault(k, {"candidate": 0, "reference": 0})
            for side in old:
                old[side] += v[side]
        x["seconds"] = round(x["seconds"] + time.time() - t0, 1)
        t0 = time.time()
        x["updated"] = now()
        s = penta_stats(x["penta"])
        x["result"] = {k: round(s[k], 4) for k in ("games", "elo", "ci95", "nelo", "nelo_ci95", "los")}
        if x["kind"] == "sprt":
            v = llr(x["penta"], *x["bounds"])
            x["result"]["llr"] = round(v, 3)
            bound = math.log((1 - 0.05) / 0.05)
            if v >= bound:
                x["status"], x["decision"] = "done", "accepted"
            elif v <= -bound:
                x["status"], x["decision"] = "done", "rejected"
        if x["status"] == "running" and sum(x["penta"]) * 2 >= x["max_games"]:
            x["status"] = "done"
            x["decision"] = "inconclusive" if x["kind"] == "sprt" else "completed"
        save_json(path, x)
        print(f"[{dt.datetime.now():%H:%M:%S}] x{conc} {summary(x)}"
              + (f" -> {x['decision']}" if x["status"] == "done" else ""), flush=True)
        if max_minutes is not None and x["status"] == "running":
            if (time.time() - START) / 60 >= max_minutes:
                break
    return x


def replay(eid: str, engine: str, games: int, workers: int) -> None:
    """Play some games of a match with a clock in nodes again, with another build as the candidate.
    If every move is the same, the result of the match holds for that build as well."""
    import spsa
    x = load_json(experiment_path(eid))
    if not x.get("node_clock") or x["threads"] > 1:
        sys.exit("Only one thread and a clock in nodes give the same game twice.")
    if x["reference"]["sha256"] != engine_info(x["reference"]["name"])["sha256"]:
        sys.exit(f"{x['reference']['name']} is not the build that played {eid}.")
    moves = lambda played: {(g["fen"], g["candidate_first"]): g["moves"] for g in played}
    before = moves(map(json.loads, open(PGN / f"{eid}.jsonl", encoding="utf-8")))
    fens = list(dict.fromkeys(fen for fen, _ in before))
    fens = random.Random(eid).sample(fens, min(len(fens), games // 2))
    after = moves(spsa.duel({**x, "candidate": engine_info(engine)}, fens, workers)["games"])
    same = sum(before[k] == m for k, m in after.items())
    print(f"{eid}: {same} of {len(after)} games are the same with {engine}, move by move")
    if same < len(after):
        sys.exit(1)


START = time.time()


def owner() -> str:
    """GitHub account of this checkout, or a placeholder before the first push."""
    try:
        m = re.search(r"github\.com[:/]([^/]+)/", git("remote", "get-url", "origin"))
    except subprocess.CalledProcessError:
        m = None
    return m.group(1) if m else "__OWNER__"


def resume(max_minutes: float | None) -> None:
    """Work through research/queue.txt. Every line is a lab or spsa command that can be repeated
    safely: finished work is skipped, interrupted work continues where it stopped."""
    lines = (ROOT / "research" / "queue.txt").read_text(encoding="utf-8").splitlines()
    jobs = [shlex.split(line, comments=True) for line in lines]
    for job in filter(None, jobs):
        path = experiment_path(job[2]) if job[0] == "lab" and len(job) > 2 and job[1] in ("sprt", "match") else None
        if path and path.exists() and load_json(path)["status"] == "done":
            print("done    ", summary(load_json(path)))
            continue
        if job[:2] == ["lab", "speed"] and "--id" in job and experiment_path(job[job.index("--id") + 1]).exists():
            print("done    ", " ".join(job[1:]))
            continue
        left = None if max_minutes is None else max_minutes - (time.time() - START) / 60
        if left is not None and left <= 0:
            print("Time is up. Run the same command to continue.")
            return
        print("running ", " ".join(job), flush=True)
        cmd = [sys.executable, str(ROOT / "research" / f"{job[0]}.py"), *job[1:]]
        if left is not None and job[1] in ("sprt", "match", "run", "screen"):
            cmd += ["--minutes", f"{left:.0f}"]
        if subprocess.run(cmd, cwd=ROOT).returncode:
            sys.exit("Stopped at: " + " ".join(job))
    print("The queue is finished. Add ideas to research/queue.txt, then resume again.")


def close(eid: str, conclusion: str, verdict: str | None) -> None:
    """Write down what an experiment has shown. A match that was stopped early counts as finished from then on."""
    path = next((p for p in (experiment_path(eid), ROOT / "research" / "tuning" / f"{eid}.json") if p.exists()), None)
    if not path:
        sys.exit(f"There is no record of {eid}.")
    x = load_json(path)
    if x.get("status") == "running":
        x["status"], x["decision"] = "done", "stopped"
    x["conclusion"] = conclusion
    if verdict:
        x["verdict"] = verdict
    save_json(path, x)
    print(f"{eid}: {x.get('verdict') or x.get('decision') or 'measured'}. {conclusion}")


def new_experiment(a: argparse.Namespace, kind: str) -> dict:
    path = experiment_path(a.id)
    if path.exists():
        x = load_json(path)
        for side, name in (("candidate", a.candidate), ("reference", a.reference)):
            if x[side]["sha256"] != engine_info(name)["sha256"]:
                sys.exit(f"{a.id} was started with a different {side} binary; use a new id")
        print("resuming", summary(x))
        return x
    if a.both_clocks and not (a.node_clock and all(engine_info(n)["patch"].startswith("both-clocks") for n in (a.candidate, a.reference))):
        sys.exit("--both-clocks needs --node-clock and two engines built with research/patches/both-clocks.patch")
    return {"id": a.id, "kind": kind, "title": a.title, "status": "running", "decision": None, "hypothesis": a.why,
            "candidate": engine_info(a.candidate), "reference": engine_info(a.reference),
            "options_candidate": dict(o.split("=", 1) for o in a.opt), "options_reference": dict(o.split("=", 1) for o in a.opt_ref),
            "limit": f"nodes={a.nodes}" if a.nodes else a.tc, "node_clock": a.node_clock,
            **({"both_clocks": True} if a.both_clocks else {}), **({"nodes_per_ms": a.per_ms} if a.per_ms else {}),
            "threads": a.threads, "hash": a.hash,
            "book": a.book, "opening_offset": a.offset, "variant": a.variant,
            **({"bounds": [a.elo0, a.elo1], "alpha": 0.05, "beta": 0.05} if kind == "sprt" else {}),
            "max_games": a.games, "chunk": a.chunk, "concurrency": a.concurrency, "hardware": hardware(),
            "created": now(), "updated": now(), "seconds": 0.0, "penta": [0] * 5, "wld": [0] * 3, "issues": {}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="build an engine from a commit or from the working tree")
    b.add_argument("name")
    b.add_argument("--ref", help="git commit; omit to build the working tree")
    b.add_argument("--comp", default="clang", choices=["clang", "gcc"])
    b.add_argument("--arch")
    b.add_argument("--jobs", type=int, default=4)
    b.add_argument("--extra", default="", help="extra make arguments")
    b.add_argument("--define", default="", help="extra compiler flags, e.g. -DBOBBY_TUNE")
    b.add_argument("--patch", help="apply this patch to a copy of the sources first, see research/patches")
    b.add_argument("--no-pgo", action="store_true")
    b.add_argument("--force", action="store_true")

    s = sub.add_parser("speed", help="compare nodes per second (last name is the reference)")
    s.add_argument("names", nargs="+")
    s.add_argument("--rounds", type=int, default=8)
    s.add_argument("--bench", nargs="*", default=[])
    s.add_argument("--id", help="keep the result as an experiment record")
    s.add_argument("--title", default="")

    for kind, text in (("sprt", "sequential test of a candidate against a reference"),
                       ("match", "fixed-length match")):
        m = sub.add_parser(kind, help=text)
        m.add_argument("id")
        m.add_argument("candidate")
        m.add_argument("reference")
        m.add_argument("--tc", default="10+0.1")
        m.add_argument("--nodes", type=int, help="fixed nodes per move instead of a clock")
        m.add_argument("--node-clock", action="store_true", help="count the clock in nodes, 1000 per millisecond, "
                                                                 "so that a busy PC does not matter")
        m.add_argument("--per-ms", type=int, help="nodes per millisecond of that clock; with 100, 10+0.1 is as short as "
                                                  "1+0.01, and the engines still plan as for 10+0.1")
        m.add_argument("--both-clocks", action="store_true", help="also tell each engine the clock of the other one, as on a "
                                                                  "real clock; needs builds with research/patches/both-clocks.patch")
        m.add_argument("--games", type=int, default=40000 if kind == "sprt" else 2000)
        m.add_argument("--elo0", type=float, default=0.0)
        m.add_argument("--elo1", type=float, default=5.0)
        m.add_argument("--book", default="screen")
        m.add_argument("--offset", type=int, default=0, help="first opening to use")
        m.add_argument("--threads", type=int, default=1)
        m.add_argument("--hash", type=int, default=16)
        m.add_argument("--concurrency", type=int, default=5, help="cores to use at most; fewer if the PC is busy")
        m.add_argument("--chunk", type=int, default=400, help="games between saves")
        m.add_argument("--opt", action="append", default=[], help="NAME=VALUE for the candidate")
        m.add_argument("--opt-ref", action="append", default=[], help="NAME=VALUE for the reference")
        m.add_argument("--variant", default="standard", choices=["standard", "fischerandom"])
        m.add_argument("--title", default="", help="short question for the experiment tables")
        m.add_argument("--why", default="", help="hypothesis being tested")
        m.add_argument("--minutes", type=float, help="stop (resumable) after this long")

    r = sub.add_parser("replay", help="check that a recorded match also holds for another build")
    r.add_argument("id")
    r.add_argument("engine")
    r.add_argument("--games", type=int, default=100, help="how many games to play again")
    r.add_argument("--concurrency", type=int, default=5)

    c = sub.add_parser("close", help="write down what an experiment has shown, and end it if it was stopped early")
    c.add_argument("id")
    c.add_argument("conclusion")
    c.add_argument("--verdict", help="one word for the tables, such as kept or dropped")

    q = sub.add_parser("resume", help="continue the queue in research/queue.txt")
    q.add_argument("--minutes", type=float, help="stop after about this long")
    sub.add_parser("report", help="rebuild tables and charts from the records")

    a = ap.parse_args()
    if a.cmd == "resume":
        resume(a.minutes)
    elif a.cmd == "report":
        import report
        report.main()
    elif a.cmd == "build":
        build(a.name, a.ref, a.comp, a.arch, a.jobs, a.extra, not a.no_pgo, a.force, a.define, patch=a.patch)
    elif a.cmd == "speed":
        speed(a.names, a.rounds, a.bench, a.id, a.title)
    elif a.cmd == "close":
        close(a.id, a.conclusion, a.verdict)
    elif a.cmd == "replay":
        replay(a.id, a.engine, a.games, a.concurrency)
    elif a.cmd in ("sprt", "match"):
        run_experiment(new_experiment(a, a.cmd), a.minutes)


if __name__ == "__main__":
    main()
