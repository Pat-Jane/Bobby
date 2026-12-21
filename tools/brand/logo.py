#!/usr/bin/env python3
"""Bobby's mark and wordmark: the source of every logo file.

    python tools/brand/logo.py        # writes SVG, PNG and ICO files to site/assets and src/bobby.ico

The mark is a knight built from three pieces, mane, head and chest, held apart by curved seams.
Below 32 pixels the seams would close up, so small sizes use a two-piece cut.
"""
import pathlib
import re

import cv2
import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "site" / "assets"
INK, GROUND = "#f2f0ea", "#080807"

# Drawn on a 512 unit square
MARK = [
    "M192 52C194 82 186 112 172 150C140 248 138 356 157 452C160 468 152 476 140 476H100C84 476 74 466 71 450C54 338 72 214 132 128C154 98 176 76 192 52Z",
    "M238 32C246 68 268 90 302 104C368 130 426 174 452 236C468 276 446 314 404 314C364 314 340 284 302 284C262 284 238 312 231 350C225 386 230 418 241 450C245 464 237 476 223 476H206C194 476 187 470 184 458C164 360 166 256 198 158C212 114 230 74 238 32Z",
    "M304 318C344 318 378 336 402 366C426 396 436 424 438 448C440 466 428 476 412 476H292C278 476 270 468 266 456C257 424 254 396 260 364C265 336 280 318 304 318Z",
]
SMALL = [
    "M206 28C222 66 250 88 290 102C366 128 430 178 458 240C476 284 452 322 408 322C366 322 342 290 300 290C254 290 228 320 219 362C212 396 216 424 226 452C230 466 222 478 208 478H110C90 478 78 466 74 446C54 324 70 204 146 112C168 84 192 60 206 28Z",
    "M306 338C346 338 382 356 406 384C428 410 438 434 440 452C442 468 430 478 414 478H284C270 478 262 470 260 458C254 430 252 408 258 384C264 356 282 338 306 338Z",
]


def ellipse(cx, cy, rx, ry, reverse=False, k=0.5523):
    p = [(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)]
    c = [((cx + k * rx, cy - ry), (cx + rx, cy - k * ry)), ((cx + rx, cy + k * ry), (cx + k * rx, cy + ry)),
         ((cx - k * rx, cy + ry), (cx - rx, cy + k * ry)), ((cx - rx, cy - k * ry), (cx - k * rx, cy - ry))]
    if reverse:
        p = [p[0], p[3], p[2], p[1]]
        c = [(b, a) for a, b in (c[3], c[2], c[1], c[0])]
    d = f"M{p[0][0]:.0f} {p[0][1]:.0f}"
    for i in range(4):
        q, (a, b) = p[(i + 1) % 4], c[i]
        d += f"C{a[0]:.0f} {a[1]:.0f} {b[0]:.0f} {b[1]:.0f} {q[0]:.0f} {q[1]:.0f}"
    return d + "Z"


def stem(top, w=110, r=16):
    return (f"M{r} {top}H{w - r}Q{w} {top} {w} {top + r}V{-r}Q{w} 0 {w - r} 0H{r}Q0 0 0 {-r}V{top + r}Q0 {top} {r} {top}Z")


# Letters: baseline at 0, x-height 520, cap height 720. Counters run the other way round.
CAP_B = ("M16 -720H256C376 -720 450 -652 450 -545C450 -468 414 -412 350 -386C432 -364 484 -298 484 -204C484 -78 396 0 262 0H16Q0 0 0 -16V-704Q0 -720 16 -720Z"
         "M114 -434H238C298 -434 334 -468 334 -526C334 -584 298 -618 238 -618H114Z"
         "M114 -102H250C322 -102 366 -144 366 -218C366 -292 322 -334 250 -334H114Z")
LOW_O = ellipse(270, -260, 270, 272) + ellipse(270, -260, 158, 170, True)
LOW_B = stem(-740) + ellipse(284, -260, 264, 272) + ellipse(288, -260, 152, 170, True)
LOW_Y = ("M18 -520H108Q122 -520 127 -506L262 -140L388 -506Q393 -520 407 -520H494Q512 -520 506 -503L318 8"
         "C274 128 218 196 104 196H64Q48 196 48 180V112Q48 96 64 96H98C150 96 178 74 198 24L206 2L6 -503Q0 -520 18 -520Z")


def place(d, scale, x, y):
    out, cmd, i = "", "", 0
    for t in re.findall(r"[MLHVCQZ]|-?\d+(?:\.\d+)?", d):
        if t.isalpha():
            cmd, i = t, 0
            out += t
            continue
        horizontal = cmd == "H" or (cmd != "V" and i % 2 == 0)
        v = f"{float(t) * scale + (x if horizontal else y):.1f}".removesuffix(".0")
        out += (" " if i else "") + v
        i += 1
    return out


def word(scale, x, y):
    d = ""
    for glyph, width, gap in ((CAP_B, 484, 44), (LOW_O, 540, 58), (LOW_B, 548, 54), (LOW_B, 548, 18), (LOW_Y, 512, 0)):
        d += place(glyph, scale, x, y)
        x += (width + gap) * scale
    return d, x


# Lockup: the mark is 1.62 times the cap height and its base hangs a little below the baseline
LOCKUP_MARK = [place(p, 1, -56, -32) for p in MARK]
WORD, LOCKUP_W = word(0.40, 500, 372)
LOCKUP = (0, 0, round(LOCKUP_W), 452)


def svg(paths, box, fill, extra="", title="Bobby"):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{" ".join(map(str, box))}" fill="{fill}" role="img" aria-label="{title}">'
            f'{extra}<path d="{"".join(paths)}"/></svg>\n')


def contours(d):
    """Flatten a path into polygons."""
    polys, cur, pos, cmd, args = [], [], (0.0, 0.0), "", []
    need = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "Q": 4}
    for t in re.findall(r"[MLHVCQZ]|-?\d+(?:\.\d+)?", d):
        if t.isalpha():
            cmd, args = t, []
            if t == "Z":
                polys.append(np.array(cur))
                cur = []
            continue
        args.append(float(t))
        if len(args) < need[cmd]:
            continue
        a, args = args, []
        if cmd in "ML":
            pos = (a[0], a[1])
            cur.append(pos)
        elif cmd in "HV":
            pos = (a[0], pos[1]) if cmd == "H" else (pos[0], a[0])
            cur.append(pos)
        else:
            s = np.linspace(0, 1, 40)[1:, None]
            p0, *q = [np.array(pos)] + [np.array(a[i:i + 2]) for i in range(0, len(a), 2)]
            pts = ((1 - s) ** 3 * p0 + 3 * (1 - s) ** 2 * s * q[0] + 3 * (1 - s) * s ** 2 * q[1] + s ** 3 * q[2] if cmd == "C"
                   else (1 - s) ** 2 * p0 + 2 * (1 - s) * s * q[0] + s ** 2 * q[1])
            cur += [tuple(p) for p in pts]
            pos = cur[-1]
    return polys


def coverage(paths, box, width, height, over=8):
    """Antialiased coverage of the paths, fitted to width by height pixels."""
    x, y, w, h = box
    s = min(width / w, height / h) * over
    ox, oy = (width * over - w * s) / 2 - x * s, (height * over - h * s) / 2 - y * s
    img = np.zeros((height * over, width * over), np.uint8)
    for d in paths:
        for p in contours(d):
            area = np.dot(p[:, 0], np.roll(p[:, 1], -1)) - np.dot(p[:, 1], np.roll(p[:, 0], -1))
            cv2.fillPoly(img, [np.round((p * s + (ox, oy)) * 16).astype(np.int32)], 255 if area > 0 else 0, cv2.LINE_8, 4)
    return cv2.resize(img, (width, height), interpolation=cv2.INTER_AREA)


def icon(size, pad=0.17, corner=0.0):
    """The mark in ink on a ground tile."""
    small = size < 40
    inner = round(size * (1 - 2 * (0.10 if small else pad)))
    a = np.zeros((size, size), np.float32)
    o = (size - inner) // 2
    a[o:o + inner, o:o + inner] = coverage(SMALL if small else MARK, (52, 28, 408, 450), inner, inner)
    ink, ground = (np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], np.float32) for c in (INK, GROUND))
    rgb = ground + (ink - ground) * (a[..., None] / 255)
    return Image.fromarray(np.dstack([rgb, np.full((size, size), 255)]).round().astype(np.uint8), "RGBA")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    box = (52, 28, 408, 452)
    adaptive = f"<style>path{{fill:{GROUND}}}@media(prefers-color-scheme:dark){{path{{fill:{INK}}}}}</style>"
    files = {
        "mark.svg": svg(MARK, box, INK), "mark-dark.svg": svg(MARK, box, GROUND),
        "mark-small.svg": svg(SMALL, box, INK),
        "logo.svg": svg(LOCKUP_MARK + [WORD], LOCKUP, INK), "logo-dark.svg": svg(LOCKUP_MARK + [WORD], LOCKUP, GROUND),
        "favicon.svg": svg(SMALL, (28, 24, 456, 456), INK, adaptive),
    }
    for name, text in files.items():
        (OUT / name).write_text(text, encoding="utf-8", newline="\n")
    icon(180).convert("RGB").save(OUT / "apple-touch-icon.png", optimize=True)
    icon(512).convert("RGB").save(OUT / "icon-512.png", optimize=True)
    sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    images = [icon(n) for n in sizes]
    for target in (ROOT / "src" / "bobby.ico", OUT / "favicon.ico"):
        keep = images if target.parent.name == "src" else images[:6:2] + [images[3]]
        keep[-1].save(target, format="ICO", append_images=keep[:-1], sizes=[i.size for i in keep])
    print("wrote", ", ".join(files), "and icons")


if __name__ == "__main__":
    main()
