#!/usr/bin/env python3
"""Where does the engine spend its time? A sampling profiler for Windows.

Stops the search thread about a thousand times a second for a few microseconds and notes the
instruction it was at. Needs an engine with line tables:

    python research/lab.py build bobby-profile --define=-gline-tables-only
    python research/profile.py bobby-profile --seconds 30
    python research/profile.py bobby-profile --seconds 30 --lines search.cpp
"""
from __future__ import annotations

import argparse
import collections
import ctypes
import ctypes.wintypes as w
import re
import subprocess
import time

import lab
import spsa

# The first group that matches one of the inlined functions, from the inside out, gets the sample
GROUPS = [("network, evaluation", r"propagate|dpbusd|Network::evaluate|get_weight|affine|transform$"),
          ("network, updates", r"apply_|append_|accumulator|Accumulator|transform_perspective|load_tile|store_tile|record|push_back_if"),
          ("move generation and ordering", r"MovePicker|generate|score|splat_moves|route_|insertion_sort|select<"),
          ("making moves", r"do_move|undo_move|put_piece|remove_piece|move_piece|update_piece_threats|set_check_info"),
          ("legality and exchanges", r"see_ge|legal|gives_check|attackers|slider_blockers"),
          ("hash table", r"TranspositionTable|probe"),
          ("history updates", r"update_|operator<<"),
          ("search", r"")]

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi")
CONTEXT_CONTROL, RIP = 0x100001, 0xF8


class ThreadEntry(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("tid", w.DWORD), ("pid", w.DWORD),
                ("base", w.LONG), ("delta", w.LONG), ("flags", w.DWORD)]


for name, res, args in (("CreateToolhelp32Snapshot", w.HANDLE, [w.DWORD, w.DWORD]), ("OpenThread", w.HANDLE, [w.DWORD, w.BOOL, w.DWORD]),
                        ("OpenProcess", w.HANDLE, [w.DWORD, w.BOOL, w.DWORD]), ("SuspendThread", w.DWORD, [w.HANDLE]),
                        ("ResumeThread", w.DWORD, [w.HANDLE]), ("GetThreadContext", w.BOOL, [w.HANDLE, ctypes.c_void_p]),
                        ("CloseHandle", w.BOOL, [w.HANDLE]), ("GetThreadTimes", w.BOOL, [w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4)):
    f = getattr(k32, name)
    f.restype, f.argtypes = res, args
for name in ("Thread32First", "Thread32Next"):
    getattr(k32, name).argtypes = [w.HANDLE, ctypes.POINTER(ThreadEntry)]
psapi.EnumProcessModules.argtypes = [w.HANDLE, ctypes.POINTER(w.HMODULE), w.DWORD, ctypes.POINTER(w.DWORD)]


def threads(pid: int) -> list[int]:
    snap, e, out = k32.CreateToolhelp32Snapshot(4, 0), ThreadEntry(size=ctypes.sizeof(ThreadEntry)), []
    more = k32.Thread32First(snap, ctypes.byref(e))
    while more:
        if e.pid == pid:
            out.append(e.tid)
        more = k32.Thread32Next(snap, ctypes.byref(e))
    k32.CloseHandle(snap)
    return out


def busy(tid: int) -> int:
    h, t = k32.OpenThread(0x0040, False, tid), [w.FILETIME() for _ in range(4)]
    k32.GetThreadTimes(h, *map(ctypes.byref, t))
    k32.CloseHandle(h)
    return t[3].dwLowDateTime + (t[3].dwHighDateTime << 32)


def sample(engine: spsa.Engine, seconds: float) -> collections.Counter:
    pid = engine.p.pid
    process = k32.OpenProcess(0x0410, False, pid)
    module, need = w.HMODULE(), w.DWORD()
    psapi.EnumProcessModules(process, ctypes.byref(module), ctypes.sizeof(module), ctypes.byref(need))
    main = max(threads(pid), key=busy)
    h = k32.OpenThread(0x0002 | 0x0008 | 0x0040, False, main)
    raw = ctypes.create_string_buffer(1232 + 16)
    at = (ctypes.addressof(raw) + 15) & ~15  # CONTEXT must be aligned to 16 bytes
    flags, rip = ctypes.c_uint32.from_address(at + 0x30), ctypes.c_uint64.from_address(at + RIP)
    hits: collections.Counter = collections.Counter()
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        k32.SuspendThread(h)
        flags.value = CONTEXT_CONTROL
        ok = k32.GetThreadContext(h, at)
        k32.ResumeThread(h)
        if ok:
            hits[rip.value - module.value] += 1
        time.sleep(0.0005)
    return hits


def symbols(exe: str, offsets: list[int]) -> dict[int, list[tuple[str, str]]]:
    """Function and source line of every offset, the inlined function first."""
    tool = lab.WORK / "msys64" / "clang64" / "bin" / "llvm-symbolizer.exe"
    r = subprocess.run([str(tool), "--obj=" + exe, "--relative-address", "--inlines", "--basenames", "--demangle"],
                       input="\n".join(hex(o) for o in offsets) + "\n", capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = {}
    for offset, block in zip(offsets, r.stdout.split("\n\n")):
        lines = block.strip().splitlines()
        out[offset] = [(lines[i].split("(")[0], lines[i + 1].rsplit(":", 1)[0]) for i in range(0, len(lines) - 1, 2)]
    return out


def group_of(frames: list[tuple[str, str]]) -> str:
    return next(g for f in [*(f for f, _ in frames), ""] for g, pattern in GROUPS if re.search(pattern, f) and (pattern or not f))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("engine")
    ap.add_argument("--seconds", type=float, default=30)
    ap.add_argument("--lines", default="", help="also list the hottest lines of this source file")
    ap.add_argument("--top", type=int, default=32)
    a = ap.parse_args()
    e = spsa.Engine(a.engine)
    hits: collections.Counter = collections.Counter()
    fens = lab.opening_file("screen")[0].read_text(encoding="utf-8").splitlines()
    for i in range(10):
        e.new_game()
        e.send(f"position fen {fens[7919 * i]}")
        e.send("go infinite")
        e.p.stdin.flush()
        time.sleep(0.2)
        hits += sample(e, a.seconds / 10)
        e.send("stop")
        e.read("bestmove")
    e.close()
    names, total = symbols(str(lab.ENGINES / (a.engine + lab.EXE)), list(hits)), sum(hits.values())
    own, whole, line, group = (collections.Counter() for _ in range(4))
    for offset, n in hits.items():
        frames = names.get(offset) or [("?", "?")]
        own[frames[0][0]] += n
        group[group_of(frames)] += n
        for f in {f for f, _ in frames}:
            whole[f] += n
        if a.lines:
            for _, where in frames:
                if where.startswith(a.lines):
                    line[where] += n
                    break
    print(f"{total} samples")
    for g, n in group.most_common():
        print(f"{100 * n / total:7.1f}%  {g}")
    print(f"\n{'itself':>8s} {'with inlined':>13s}")
    for f, n in own.most_common(a.top):
        print(f"{100 * n / total:7.1f}% {100 * whole[f] / total:12.1f}%  {f[:110]}")
    for where, n in line.most_common(a.top):
        print(f"{100 * n / total:7.2f}%  {where}")


if __name__ == "__main__":
    main()
