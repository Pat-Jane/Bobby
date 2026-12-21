#!/usr/bin/env python3
"""Sculpt Bobby's knight and write it as a point cloud for the ASCII renderer.

The head is an original profile, inflated into a solid by its distance field and carved with
relief (eye, nostril, mouth, cheek, mane). It stands on a turned base. The output holds, for
each surface point, position, normal and a cavity term used as cheap ambient occlusion.

    python tools/brand/knight_model.py site/assets/knight.bin
"""
import sys

import cv2
import numpy as np

W, H, U = 1040, 1300, 372.0  # canvas size and pixels per model unit


def bezier(points, n=60):
    """Points: start, then groups of (control, control, end)."""
    out, p0 = [], np.array(points[0], float)
    for i in range(1, len(points), 3):
        a, b, c = (np.array(q, float) for q in points[i:i + 3])
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * a + 3 * (1 - t) * t ** 2 * b + t ** 3 * c)
        p0 = c
    return np.vstack(out)


PROFILE = bezier([
    (250, 1200),
    (166, 1016), (132, 742), (206, 520),      # crest of the neck
    (252, 384), (344, 262), (470, 222),
    (470, 186), (478, 146), (504, 108),       # ear
    (546, 136), (580, 172), (596, 212),
    (668, 226), (726, 284), (756, 356),       # forehead
    (788, 432), (866, 520), (936, 592),       # bridge of the nose
    (982, 640), (996, 700), (966, 744),       # muzzle
    (944, 776), (906, 786), (870, 774),       # upper lip
    (854, 818), (802, 838), (756, 814),       # chin
    (706, 788), (650, 772), (600, 794),       # jaw
    (540, 820), (508, 866), (524, 924),       # throat
    (546, 996), (664, 1030), (722, 1100),     # chest
    (748, 1132), (762, 1164), (766, 1200),
    (600, 1200), (430, 1200), (250, 1200),
])


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def head():
    mask = np.zeros((H, W), np.uint8)
    cv2.fillPoly(mask, [np.round(PROFILE * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    d = cv2.distanceTransform((mask > 127).astype(np.uint8), cv2.DIST_L2, 5)
    d = cv2.GaussianBlur(d, (0, 0), 3) * (mask > 127)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)

    # Half thickness: broad at the shoulders, slim at the muzzle and the ears
    t = 0.50 - 0.20 * smooth(1200 - y, 0, 700)
    t = t - 0.07 * smooth(x, 660, 940) * (y < 800)
    t = t * (0.42 + 0.58 * smooth(y, 120, 300))
    round_over = 128 - 54 * smooth(x, 620, 900) * (y < 800) - 70 * smooth(300 - y, 0, 160)
    s = np.clip(d / round_over, 0, 1)
    h = t * np.sqrt(np.clip(1 - (1 - s) ** 2, 0, 1))

    def blob(cx, cy, rx, ry, angle=0.0):
        c, q = np.cos(angle), np.sin(angle)
        u, v = (x - cx) * c + (y - cy) * q, -(x - cx) * q + (y - cy) * c
        return np.exp(-((u / rx) ** 2 + (v / ry) ** 2))

    inside = smooth(d, 4, 26)
    h += inside * 0.075 * blob(588, 640, 122, 132)                   # cheek
    h -= inside * 0.060 * blob(738, 664, 32, 118, 0.75)              # hollow before the cheek
    h += inside * 0.060 * blob(674, 372, 80, 30, 0.80)               # brow
    h -= inside * 0.135 * blob(688, 436, 46, 27, 0.75)               # eye socket
    h += inside * 0.075 * blob(691, 441, 18, 15)                     # eye
    h -= inside * 0.110 * blob(914, 680, 22, 30, 0.5)                # nostril
    h -= inside * 0.090 * blob(896, 746, 82, 10, 0.10)                # mouth
    h -= smooth(d, 2, 10) * 0.060 * blob(536, 176, 18, 44, -0.25)     # inside of the ear
    h -= inside * 0.065 * blob(492, 890, 62, 190, -0.20)             # line of the throat

    # Mane: locks falling back from the crest, separated by grooves
    crest = PROFILE[:120]
    dist = np.full((H, W), 1e9, np.float32)
    along = np.zeros((H, W), np.float32)
    seg = np.cumsum(np.r_[0, np.hypot(*np.diff(crest, axis=0).T)])
    for (cx, cy), l in zip(crest[::2], seg[::2]):
        e = np.hypot(x - cx, y - cy)
        near = e < dist
        dist[near], along[near] = e[near], l
    band = (1 - smooth(dist, 112, 146)) * (y > 215)
    lock = np.abs(np.sin((along - 0.62 * dist) * np.pi / 152))
    h += inside * band * (0.085 * lock ** 0.6 - 0.045)
    h -= inside * 0.085 * np.exp(-((dist - 140) / 13) ** 2) * (y > 230)

    h = cv2.GaussianBlur(np.maximum(h, 0).astype(np.float32), (0, 0), 2.2) * (mask > 127)
    gx, gy = cv2.Sobel(h, cv2.CV_32F, 1, 0, scale=U / 8), cv2.Sobel(h, cv2.CV_32F, 0, 1, scale=U / 8)
    cavity = cv2.GaussianBlur(h, (0, 0), 16) - h  # positive in hollows
    return mask > 127, h, gx, gy, cavity


def sample_head(n, rng):
    mask, h, gx, gy, cav = head()
    area = np.minimum(np.sqrt(1 + gx ** 2 + gy ** 2), 7) * mask
    cdf = np.cumsum(area.ravel())
    pos, nor, occ = [], [], []

    def add(fx, fy, z, normal, cavity):
        pos.append(np.c_[(fx - 512) / U, (1200 - fy) / U + 0.55, z])
        nor.append(normal / np.linalg.norm(normal, axis=1, keepdims=True))
        occ.append(cavity)

    for side in (1, -1):
        # Stratified sampling along the raster gives even coverage with few gaps
        u = (np.arange(n // 2) + rng.random(n // 2)) / (n // 2) * cdf[-1]
        i = np.searchsorted(cdf, u)
        yy, xx = np.unravel_index(i, mask.shape)
        fx, fy = xx + rng.random(len(i)), yy + rng.random(len(i))
        # The profile has one ear. Lean it outwards on each side, and give it an inner face.
        lean = 0.21 * smooth(262 - fy, 0, 110)
        face = np.where((fy < 226) & (rng.random(len(i)) < 0.45), -1, 1)
        g = np.c_[-gx[yy, xx], gy[yy, xx], side * face]
        add(fx, fy, side * (lean + face * h[yy, xx] * 0.9 ** (fy < 226)), g, cav[yy, xx])

    # Close the seam on the centre line, where the surface turns edge-on
    outline = PROFILE[(PROFILE[:, 1] < 1190) & (PROFILE[:, 1] > 224)]
    step = np.hypot(*np.diff(np.vstack([outline, outline[:1]]), axis=0).T)
    step[step > 40] = 0
    k = rng.choice(len(outline), n // 6, p=step / step.sum())
    nxt = outline[(k + 1) % len(outline)]
    q = outline[k] + rng.random((len(k), 1)) * (nxt - outline[k])
    tangent = nxt - outline[k]
    out = np.c_[tangent[:, 1], -tangent[:, 0]]
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    inner = np.round(q - out * 5).astype(int)
    if h[inner[:, 1], inner[:, 0]].mean() < h[np.round(q + out * 5).astype(int)[:, 1],
                                              np.round(q + out * 5).astype(int)[:, 0]].mean():
        out = -out
        inner = np.round(q - out * 5).astype(int)
    w = h[inner[:, 1], inner[:, 0]]
    z = (rng.random(len(k)) * 2 - 1)
    add(q[:, 0] - out[:, 0] * 2, q[:, 1] - out[:, 1] * 2, z * w,
        np.c_[out[:, 0], -out[:, 1], z * 0.7], np.zeros(len(k)))
    return np.vstack(pos), np.vstack(nor), np.concatenate(occ)


# Radius over height for the turned base, bottom to top
BASE = [(0.0, 0.0), (1.00, 0.0), (1.06, 0.04), (1.06, 0.16), (1.00, 0.21), (0.92, 0.23), (0.92, 0.28),
        (0.84, 0.34), (0.79, 0.41), (0.82, 0.45), (0.87, 0.48), (0.87, 0.54), (0.81, 0.58), (0.60, 0.60), (0.0, 0.60)]


def sample_base(n, rng):
    p = np.array(BASE)
    a, b = p[:-1], p[1:]
    length = np.hypot(*(b - a).T)
    area = length * (a[:, 0] + b[:, 0]) + 1e-9
    k = rng.choice(len(area), n, p=area / area.sum())
    t = rng.random(n)
    r, y = a[k, 0] + t * (b[k, 0] - a[k, 0]), a[k, 1] + t * (b[k, 1] - a[k, 1])
    phi = (np.arange(n) * 0.6180339887498949 % 1) * 2 * np.pi
    e = (b - a)[k]
    nr, ny = e[:, 1], -e[:, 0]
    m = np.hypot(nr, ny)
    nor = np.c_[nr / m * np.cos(phi), ny / m, nr / m * np.sin(phi)]
    groove = np.exp(-((y - 0.22) / 0.03) ** 2) + 0.9 * np.exp(-((y - 0.42) / 0.04) ** 2)
    return np.c_[r * np.cos(phi), y, r * np.sin(phi)], nor, groove * 0.03


def main():
    rng = np.random.default_rng(8)
    p1, n1, c1 = sample_head(32000, rng)
    p2, n2, c2 = sample_base(18000, rng)
    p, n, c = np.vstack([p1, p2]), np.vstack([n1, n2]), np.concatenate([c1, c2])
    # Drop base points hidden under the neck
    keep = ~((np.abs(p[:, 1] - 0.60) < 1e-6) & (np.hypot(p[:, 0], p[:, 2]) < 0.3))
    p, n, c = p[keep], n[keep], c[keep]
    order = rng.permutation(len(p))  # any prefix is an even subset: small screens draw fewer points
    p, n, c = p[order], n[order], c[order]
    p[:, 1] -= 1.80
    scale = np.abs(p).max()
    data = np.empty((len(p), 10), np.uint8)
    q = np.clip(np.round(p / scale * 32767), -32767, 32767).astype("<i2")
    data[:, 0:6] = q.view(np.uint8).reshape(len(p), 6)
    data[:, 6:9] = np.round(n * 127).astype(np.int8).view(np.uint8)
    data[:, 9] = np.clip(128 + c * 2200, 0, 255).astype(np.uint8)
    data.tofile(sys.argv[1])
    print(f"{len(p)} points, {data.nbytes / 1024:.0f} KiB, half size {scale:.3f}")


if __name__ == "__main__":
    main()
