"""Draw frames from knight_frames.js as images."""
import json
import pathlib
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[2]
FONT = ROOT / "work/fonts/IBMPlexMono-Regular.ttf"
INK, GROUND = np.array([242, 240, 234], np.float32), np.array([8, 8, 7], np.float32)


def alpha(level, levels=32):
    return 0.10 + 0.90 * (level / (levels - 1)) ** 0.92 if level else 0.0


def frames(cols, rows, count, scratch, **options):
    subprocess.run(["node", str(ROOT / "tools/brand/knight_frames.js"), str(scratch), str(cols), str(rows),
                    str(count), json.dumps(options)], check=True)
    return np.fromfile(scratch, np.uint8).reshape(count, rows, cols, 2)


class Painter:
    """Glyph cells at any size, cached, blended onto the ground colour."""

    def __init__(self, cell_w, cell_h, font_px, font=FONT):
        self.w, self.h = cell_w, cell_h
        self.font = ImageFont.truetype(str(font), font_px * 4)
        self.cache = {}

    def glyph(self, code):
        if code not in self.cache:
            image = Image.new("L", (round(self.w * 4), round(self.h * 4)))
            ImageDraw.Draw(image).text((image.width / 2, image.height * 0.76), chr(code), font=self.font, fill=255, anchor="ms")
            self.cache[code] = np.asarray(image.resize((round(self.w), round(self.h)), Image.LANCZOS), np.float32) / 255
        return self.cache[code]

    def mask(self, frame):
        rows, cols = frame.shape[:2]
        w, h = round(self.w), round(self.h)
        out = np.zeros((rows * h, cols * w), np.float32)
        for r, c in zip(*np.nonzero(frame[:, :, 1])):
            out[r * h:(r + 1) * h, c * w:(c + 1) * w] = self.glyph(int(frame[r, c, 0])) * alpha(int(frame[r, c, 1]))
        return out


def blend(mask):
    return np.uint8(np.clip(GROUND + (INK - GROUND) * mask[..., None], 0, 255))
