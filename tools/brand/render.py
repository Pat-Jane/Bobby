#!/usr/bin/env python3
"""Render the README banner, the knight GIF, the social preview and the release artwork.

    python tools/brand/render.py [banner] [knight] [social] [release] [--version 0.1.0]

Everything is drawn from the website's own renderer and typefaces, so the artwork cannot drift
away from the site. Needs numpy, Pillow and Node.
"""
import argparse
import pathlib
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from ascii_art import GROUND, INK, ROOT, Painter, frames  # noqa: E402

SANS = ROOT / "work/fonts/HankenGrotesk.ttf"
MONO = ROOT / "work/fonts/IBMPlexMono-Regular.ttf"
SCRATCH = ROOT / "work/scratch/knight.raw"
DOCS = ROOT / "docs/assets"
SS = 4  # supersampling for type


def write(mask, xy, text, size, tracking=0.0, weight=500, font=SANS, level=1.0, anchor="l"):
    """Add tightly tracked text to a coverage mask, at sub-pixel positions."""
    f = ImageFont.truetype(str(font), size * SS)
    if font == SANS:
        f.set_variation_by_axes([weight])
    widths = [f.getlength(text[: i + 1]) - f.getlength(text[:i]) + tracking * size * SS for i in range(len(text))]
    x, y = xy
    if anchor == "r":
        x -= sum(widths) / SS
    if anchor == "m":
        x -= sum(widths) / SS / 2
    layer = Image.new("L", (mask.shape[1] * SS, round(size * 1.5) * SS))
    d, at = ImageDraw.Draw(layer), x * SS
    for ch, w in zip(text, widths):
        d.text((at, size * 1.1 * SS), ch, font=f, fill=255, anchor="ls")
        at += w
    layer = np.asarray(layer.resize((mask.shape[1], round(size * 1.5)), Image.LANCZOS), np.float32) / 255
    top = round(y - size * 1.1)
    a, b = max(top, 0), min(top + layer.shape[0], mask.shape[0])
    mask[a:b] = np.maximum(mask[a:b], layer[a - top:b - top] * level)


def vector(mask, name, x, y, height):
    """Draw one of the site's SVG files: filled paths, with the non-zero winding rule."""
    svg = (ROOT / "site/assets" / name).read_text(encoding="utf-8")
    box = [float(v) for v in re.search(r'viewBox="([^"]+)"', svg)[1].split()]
    k = height * SS / box[3]
    size = (round(box[2] * k), round(height * SS))
    ink = np.zeros(size[::-1], bool)
    for path in re.findall(r' d="([^"]+)"', svg):
        winding = np.zeros(size[::-1], np.int16)
        for loop in outline(path):
            area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(loop, loop[1:] + loop[:1]))
            shape = Image.new("1", size)
            ImageDraw.Draw(shape).polygon([((px - box[0]) * k, (py - box[1]) * k) for px, py in loop], fill=1)
            winding += np.asarray(shape, np.int16) * (1 if area > 0 else -1)
        ink |= winding != 0
    layer = Image.fromarray(np.uint8(ink) * 255).resize((size[0] // SS, size[1] // SS), Image.LANCZOS)
    layer = np.asarray(layer, np.float32) / 255
    h, w = layer.shape
    mask[y:y + h, x:x + w] = np.maximum(mask[y:y + h, x:x + w], layer)
    return w


def outline(path):
    """Flatten the M, L, H, V, Q, C and Z commands of an SVG path with absolute coordinates."""
    loops, pts, cur = [], [], (0.0, 0.0)
    for cmd, args in re.findall(r"([A-Za-z])([^A-Za-z]*)", path):
        v = [float(n) for n in re.findall(r"-?\d*\.?\d+", args)]
        if cmd == "M":
            if pts:
                loops.append(pts)
            pts = [(v[0], v[1])]
            pts += list(zip(v[2::2], v[3::2]))
            cur = pts[-1]
        elif cmd == "L":
            pts += list(zip(v[::2], v[1::2]))
            cur = pts[-1]
        elif cmd in "HV":
            for n in v:
                cur = (n, cur[1]) if cmd == "H" else (cur[0], n)
                pts.append(cur)
        elif cmd == "Q":
            for i in range(0, len(v), 4):
                p0, p1, p2 = cur, v[i:i + 2], v[i + 2:i + 4]
                for n in range(1, 17):
                    t = n / 16
                    pts.append(tuple((1 - t) ** 2 * p0[k] + 2 * (1 - t) * t * p1[k] + t * t * p2[k] for k in (0, 1)))
                cur = tuple(p2)
        elif cmd == "C":
            for i in range(0, len(v), 6):
                p0, p1, p2, p3 = cur, v[i:i + 2], v[i + 2:i + 4], v[i + 4:i + 6]
                for s in range(1, 25):
                    t = s / 24
                    pts.append(tuple((1 - t) ** 3 * p0[k] + 3 * (1 - t) ** 2 * t * p1[k] + 3 * (1 - t) * t * t * p2[k]
                                     + t ** 3 * p3[k] for k in (0, 1)))
                cur = tuple(p3)
        elif cmd in "Zz":
            loops.append(pts)
            pts = []
        else:
            raise ValueError(f"path command {cmd}")
    return loops + ([pts] if pts else [])


def image(mask):
    return Image.fromarray(np.uint8(np.clip(GROUND + (INK - GROUND) * mask[..., None], 0, 255)))


def headline(mask, x, y, size, lines, level=1.0):
    for i, line in enumerate(lines):
        write(mask, (x, y + i * size * 1.04), line, size, tracking=-0.046, level=level)


def save_gif(path, masks, ms, levels=28):
    ramp = np.linspace(0, 1, levels)
    palette = np.uint8(np.round(GROUND + (INK - GROUND) * ramp[:, None])).reshape(-1)
    pages = []
    for m in masks:
        page = Image.fromarray(np.uint8(np.round(np.clip(m, 0, 1) * (levels - 1))), "P")
        page.putpalette(palette.tobytes())
        pages.append(page)
    path.parent.mkdir(parents=True, exist_ok=True)
    pages[0].save(path, save_all=True, append_images=pages[1:], duration=ms, loop=0, optimize=False, disposal=1)
    print(f"{path.relative_to(ROOT).as_posix()}: {len(pages)} frames, {path.stat().st_size / 1e6:.1f} MB")


def save_png(path, mask):
    path.parent.mkdir(parents=True, exist_ok=True)
    im = image(mask).quantize(64, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    im.save(path, optimize=True)
    print(f"{path.relative_to(ROOT).as_posix()}: {im.width}x{im.height}, {path.stat().st_size // 1024} KiB")


def scene(width, height, count, cell=(7, 12), font=11, **view):
    """Frames of the knight filling a canvas, with view.cx and view.cy given in pixels."""
    w, h = cell
    cols, rows = width // w + 1, height // h + 1
    opts = {"tilt": 0.17, "aspect": h / w, "board": 5.6, "light": [-0.62, 0.62, 0.62], "fade": rows * 0.24, **view}
    opts["cx"], opts["cy"], opts["scale"] = view["cx"] / w, view["cy"] / h, view["scale"] / w
    paint = Painter(w, h, font)
    for f in frames(cols, rows, count, SCRATCH, **opts):
        yield paint.mask(f)[:height, :width]


def banner():
    W, H, still = 1280, 460, np.zeros((460, 1280), np.float32)
    headline(still, 64, 214, 74, ["Bobby.", "A deeper move."])
    write(still, (66, 352), "An open-source chess engine built on Stockfish.", 20, tracking=-0.005, weight=450, level=0.64)
    # The board fades out towards the text
    fade = np.clip((np.arange(W) - 560) / 260, 0, 1) ** 1.5
    pages = [np.maximum(still, m * fade) for m in scene(W, H, 84, cx=962, cy=236, scale=196, angle=-0.62)]
    save_gif(DOCS / "banner.gif", pages, 110)
    save_png(DOCS / "banner.png", pages[0])


def knight():
    save_gif(DOCS / "knight.gif", list(scene(640, 640, 72, cx=320, cy=318, scale=262, angle=-0.62)), 110)


def social():
    W, H, still = 1280, 640, np.zeros((640, 1280), np.float32)
    vector(still, "logo.svg", 72, 64, 50)
    headline(still, 70, 402, 88, ["A deeper", "move."])
    write(still, (74, 568), "Open-source chess engine, built on Stockfish", 21, tracking=0, font=MONO, level=0.6)
    fade = np.clip((np.arange(W) - 480) / 300, 0, 1) ** 1.5
    m = next(iter(scene(W, H, 1, cx=944, cy=330, scale=272, angle=-0.55)))
    out = np.maximum(still, m * fade)
    save_png(ROOT / "site/assets/social.png", out)


def release(version):
    W, H, still = 1280, 460, np.zeros((460, 1280), np.float32)
    vector(still, "logo.svg", 64, 58, 42)
    write(still, (58, 338), version, 148, tracking=-0.055)
    write(still, (68, 392), "experimental release", 19, font=MONO, level=0.6)
    fade = np.clip((np.arange(W) - 520) / 260, 0, 1) ** 1.5
    m = next(iter(scene(W, H, 1, cx=962, cy=236, scale=196, angle=2.75)))
    save_png(DOCS / f"release-{version}.png", np.maximum(still, m * fade))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", nargs="*", default=["banner", "knight", "social", "release"])
    p.add_argument("--version", default="0.1.0")
    a = p.parse_args()
    for name in a.what:
        release(a.version) if name == "release" else {"banner": banner, "knight": knight, "social": social}[name]()


if __name__ == "__main__":
    main()
