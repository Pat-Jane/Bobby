#!/usr/bin/env python3
"""Sculpt the cod that stands for Stockfish and write it as a point cloud for the ASCII renderer.

The body is a tapering tube with an elliptical section, displaced by relief (eye, mouth, gill
cover, lateral line). The fins are thin fans with rays: three on the back and two below, as a
cod has them. The fish is laid along a curved spine and dives with its head to the lower left.
The file format is the one of knight_model.py.

    python tools/brand/cod_model.py site/assets/cod.bin
"""
import sys

import numpy as np

from knight_model import bezier, smooth

LENGTH = 2.30                    # from snout to tail in model units; the knight is 2 units tall

# Outline without fins. x runs from the snout (0) to the end of the tail (1), y towards the back
BACK = bezier([(0.000, -0.012), (0.006, 0.030), (0.052, 0.072), (0.112, 0.096), (0.180, 0.124), (0.250, 0.138), (0.330, 0.137),
               (0.480, 0.134), (0.660, 0.086), (0.860, 0.030), (0.880, 0.026), (0.890, 0.024), (0.900, 0.023)])
BELLY = bezier([(0.000, -0.012), (0.002, -0.034), (0.020, -0.056), (0.050, -0.074), (0.130, -0.118), (0.230, -0.146), (0.340, -0.144),
                (0.500, -0.142), (0.680, -0.074), (0.860, -0.030), (0.880, -0.026), (0.890, -0.024), (0.900, -0.023)])
SIDE = bezier([(0.000, 0.000), (0.004, 0.030), (0.040, 0.052), (0.100, 0.072), (0.170, 0.092), (0.240, 0.102), (0.310, 0.100),
               (0.480, 0.094), (0.680, 0.050), (0.860, 0.014), (0.880, 0.012), (0.890, 0.010), (0.900, 0.009)])

# Fins: base on the body from a to b, outer edge as a curve from a to b, number of rays
FINS = [
    (0.300, 0.440, [(0.300, 0.130), (0.318, 0.186), (0.356, 0.236), (0.404, 0.262), (0.420, 0.270), (0.430, 0.258), (0.430, 0.242),
                    (0.428, 0.200), (0.436, 0.158), (0.446, 0.124)], 5),
    (0.462, 0.660, [(0.462, 0.122), (0.490, 0.176), (0.530, 0.212), (0.576, 0.228), (0.592, 0.232), (0.602, 0.222), (0.604, 0.206),
                    (0.606, 0.160), (0.630, 0.110), (0.668, 0.078)], 6),
    (0.688, 0.838, [(0.688, 0.072), (0.710, 0.116), (0.742, 0.146), (0.778, 0.158), (0.792, 0.162), (0.802, 0.152), (0.802, 0.138),
                    (0.802, 0.102), (0.820, 0.066), (0.846, 0.034)], 5),
    (0.500, 0.672, [(0.500, -0.124), (0.526, -0.176), (0.562, -0.208), (0.604, -0.222), (0.620, -0.226), (0.630, -0.216), (0.630, -0.200),
                    (0.628, -0.156), (0.646, -0.108), (0.680, -0.074)], 6),
    (0.694, 0.834, [(0.694, -0.070), (0.716, -0.110), (0.746, -0.136), (0.780, -0.146), (0.794, -0.150), (0.802, -0.140), (0.802, -0.126),
                    (0.802, -0.094), (0.818, -0.062), (0.842, -0.034)], 5),
]
TAIL = bezier([(0.872, 0.024), (0.914, 0.044), (0.950, 0.084), (0.976, 0.130), (0.984, 0.146), (1.004, 0.140), (1.000, 0.120),
               (0.984, 0.076), (0.976, 0.036), (0.976, 0.000), (0.976, -0.036), (0.984, -0.076), (1.000, -0.120),
               (1.004, -0.140), (0.984, -0.146), (0.976, -0.130), (0.950, -0.084), (0.914, -0.044), (0.872, -0.024)])


def gauss(x, y, cx, cy, rx, ry, angle=0.0):
    c, s = np.cos(angle), np.sin(angle)
    u, v = (x - cx) * c + (y - cy) * s, -(x - cx) * s + (y - cy) * c
    return np.exp(-((u / rx) ** 2 + (v / ry) ** 2))


def line(x, y, points, width):
    """Closeness (0..1) to a polyline."""
    p = np.array(points)
    best = np.full(np.broadcast(x, y).shape, 1e9)
    for a, b in zip(p[:-1], p[1:]):
        d = b - a
        t = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / (d @ d), 0, 1)
        best = np.minimum(best, np.hypot(x - a[0] - t * d[0], y - a[1] - t * d[1]))
    return np.exp(-(best / width) ** 2)


GILL = bezier([(0.226, 0.108), (0.272, 0.070), (0.290, 0.010), (0.270, -0.050), (0.256, -0.090), (0.226, -0.116), (0.190, -0.130)])[::6]
CHEEK = bezier([(0.166, 0.060), (0.196, 0.030), (0.204, -0.020), (0.184, -0.060), (0.170, -0.084), (0.140, -0.092), (0.110, -0.088)])[::6]
LATERAL = bezier([(0.270, 0.074), (0.340, 0.094), (0.420, 0.080), (0.500, 0.034), (0.560, 0.002), (0.620, 0.000), (0.700, 0.000), (0.780, 0.000), (0.850, 0.000), (0.900, 0.000)])[::6]
MOUTH = [(-0.004, -0.022), (0.034, -0.028), (0.076, -0.042), (0.118, -0.068)]
EYE = (0.112, 0.036)


def body(n, rng):
    """Points on the trunk and head."""
    nu, nv = 1400, 720
    u = np.linspace(0, 1, nu) ** 1.35 * 0.90          # finer steps at the snout
    v = np.linspace(0, 2 * np.pi, nv, endpoint=False)
    top, low, side = (np.interp(u, c[:, 0], c[:, 1]) for c in (BACK, BELLY, SIDE))
    mid, r = ((top + low) / 2)[:, None], ((top - low) / 2)[:, None]
    x = np.repeat(u[:, None], nv, 1)
    y = mid + r * np.cos(v)
    z = side[:, None] * np.sign(np.sin(v)) * np.abs(np.sin(v)) ** 0.92

    front = 1 - smooth(x, 0.05, 0.22)
    gill, cheek, mouth = line(x, y, GILL + (0.012, 0), 0.017), line(x, y, CHEEK, 0.010), line(x, y, MOUTH, 0.016)
    lateral = line(x, y, LATERAL, 0.0105) * (1 - front)
    eye = np.hypot((x - EYE[0]), (y - EYE[1]))
    h = 0.012 * smooth(line(x, y, GILL, 0.034), 0.2, 1.0) * (x < 0.30)
    h -= 0.020 * gill + 0.007 * cheek + 0.018 * mouth + 0.004 * lateral
    h += 0.006 * gauss(x, y, 0.050, -0.010, 0.060, 0.016, -0.25)     # upper lip
    h += 0.012 * gauss(x, y, 0.150, -0.040, 0.050, 0.040)            # jaw muscle
    h -= 0.016 * np.exp(-(eye / 0.056) ** 2)
    h += 0.030 * np.exp(-(eye / 0.034) ** 2)

    p = np.stack([x, y, z], -1)

    def normals(q):
        du = np.gradient(q, axis=0)
        dv = np.roll(q, -1, 1) - np.roll(q, 1, 1)
        m = np.cross(du, dv)
        return m, np.linalg.norm(m, axis=-1)

    m, a = normals(p)
    m /= np.maximum(a, 1e-12)[..., None]
    if (m[..., 2] * z).sum() < 0:
        m = -m
    p = p + m * h[..., None]
    k, area = normals(p)
    k /= np.maximum(area, 1e-12)[..., None]
    if (k * m).sum() < 0:
        k = -k

    # Tone: dark in grooves, pale along the lateral line and below, freckled above it
    tone = 0.52 * gill + 0.12 * cheek + 0.50 * mouth - 0.30 * lateral - 0.16 * smooth(-y, 0.02, 0.12) - 0.10 * front
    tone += 0.52 * np.exp(-((eye - 0.047) / 0.010) ** 2) - 0.36 * (eye < 0.038) + 0.90 * np.exp(-(eye / 0.016) ** 2)
    tone += 0.30 * gauss(x, y, 0.044, 0.028, 0.009, 0.007)            # nostril
    for _ in range(120):
        cx, cy = rng.uniform(0.32, 0.86), rng.uniform(0.02, 0.13)
        s, zz = rng.uniform(0.010, 0.016), rng.choice([-1, 1])
        near = (np.abs(u - cx) < 0.03)
        spot = gauss(x[near], y[near], cx, cy, s, s * 0.85) * (np.sign(z[near]) == zz)
        tone[near] = np.maximum(tone[near], 0.30 * spot)
    cdf = np.cumsum(area.ravel())
    i = np.searchsorted(cdf, (np.arange(n) + rng.random(n)) / n * cdf[-1])
    return p.reshape(-1, 3)[i], k.reshape(-1, 3)[i], tone.ravel()[i]


def fan(n, rng, base, edge, rays, depth=0.0, lift=0.0, tone=0.0):
    """A thin sheet between a base line and an outer edge, folded lightly along its rays."""
    base, edge = np.asarray(base, float), np.asarray(edge, float)
    la, lb = (np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))] for c in (base, edge))
    grid = np.linspace(0, 1, 400)
    A = np.stack([np.interp(grid * la[-1], la, base[:, k]) for k in (0, 1)], 1)
    B = np.stack([np.interp(grid * lb[-1], lb, edge[:, k]) for k in (0, 1)], 1)
    width = np.hypot(*(B - A).T) + 1e-4
    span = np.hypot(*np.gradient((A + B) / 2, axis=0).T) + 1e-5
    cdf = np.cumsum(width * span)
    i = np.searchsorted(cdf, rng.random(n) * cdf[-1]).clip(0, 399)
    t = np.sqrt(rng.random(n))                          # the sheet widens outwards
    q = A[i] * (1 - t[:, None]) + B[i] * t[:, None]
    d = B[i] - A[i]
    across = np.c_[-d[:, 1], d[:, 0]] / np.hypot(*d.T)[:, None]
    wave = np.cos(2 * np.pi * rays * grid[i])
    side = rng.choice([-1.0, 1.0], n)
    normal = np.c_[across * (0.75 * wave)[:, None], side]
    return (np.c_[q, depth + lift * t + side * 0.004], normal / np.linalg.norm(normal, axis=1, keepdims=True),
            tone + 0.14 * (np.sin(2 * np.pi * rays * grid[i]) < -0.55) + 0.05 * (1 - t))


def outline(curve, a, b):
    x = np.linspace(a, b, 60)
    return np.c_[x, np.interp(x, curve[:, 0], curve[:, 1]) * 0.94]


def spine(p, m):
    """Lay the straight fish along a curved axis and turn it into its dive."""
    s = np.linspace(-0.2, 1.2, 2001)
    angle = np.radians(66 - 34 * s)                      # steeper at the head, flatter at the tail
    c = np.cumsum(np.c_[np.cos(angle), np.sin(angle)], 0) * (s[1] - s[0])
    at = lambda q: np.stack([np.interp(q, s, v) for v in (c[:, 0], c[:, 1], np.cos(angle), np.sin(angle))], 1)
    f = at(p[:, 0])
    out = np.c_[f[:, 0] - f[:, 3] * p[:, 1], f[:, 1] + f[:, 2] * p[:, 1], p[:, 2]]
    nor = np.c_[f[:, 2] * m[:, 0] - f[:, 3] * m[:, 1], f[:, 3] * m[:, 0] + f[:, 2] * m[:, 1], m[:, 2]]
    return out, nor


def main():
    rng = np.random.default_rng(19)
    parts = [body(19000, rng)]
    for a, b, edge, rays in FINS:
        curve = bezier(edge)
        parts.append(fan(1500 if b - a > 0.16 else 1150, rng, outline(BACK if edge[0][1] > 0 else BELLY, a, b), curve, rays))
    parts.append(fan(2600, rng, np.c_[np.full(40, 0.872), np.linspace(0.026, -0.026, 40)], TAIL, 7))
    for side in (1, -1):                                  # pectoral and pelvic fins, on both flanks
        z = side * 0.098
        q, m, t = fan(900, rng, [(0.300, 0.020), (0.302, -0.028)],
                      bezier([(0.300, 0.020), (0.350, 0.034), (0.410, 0.020), (0.438, -0.010), (0.446, -0.022), (0.436, -0.034), (0.420, -0.036),
                              (0.380, -0.040), (0.336, -0.040), (0.302, -0.028)]), 4, z, side * 0.034, -0.06)
        parts.append((q, m, t))
        q, m, t = fan(420, rng, [(0.232, -0.126), (0.262, -0.132)],
                      bezier([(0.232, -0.126), (0.240, -0.160), (0.262, -0.196), (0.290, -0.214), (0.300, -0.218), (0.306, -0.210), (0.302, -0.200),
                              (0.290, -0.180), (0.276, -0.156), (0.262, -0.132)]), 2, side * 0.034, side * 0.02, -0.02)
        parts.append((q, m, t))
    barbel = bezier([(0.052, -0.074), (0.050, -0.090), (0.054, -0.106), (0.066, -0.118)])
    i = rng.integers(0, len(barbel), 140)
    parts.append((np.c_[barbel[i] + rng.normal(0, 0.0016, (140, 2)), rng.normal(0, 0.002, 140)],
                  np.tile([0.0, 0.2, 0.98], (140, 1)) * np.c_[np.ones(140), np.ones(140), rng.choice([-1, 1], 140)], np.zeros(140)))

    p, m, c = (np.concatenate([q[k] for q in parts]) for k in range(3))
    p, m = spine(p, m)
    p *= LENGTH
    p[:, :2] -= (p[:, :2].min(0) + p[:, :2].max(0)) / 2
    order = rng.permutation(len(p))                       # any prefix is an even subset
    p, m, c = p[order], m[order], c[order]
    print("size", np.ptp(p, axis=0).round(3), "tone", c.min().round(2), c.max().round(2))
    if np.abs(p).max() > 1:
        sys.exit("the model does not fit the format: shorten LENGTH")
    data = np.empty((len(p), 10), np.uint8)
    data[:, 0:6] = np.round(p * 32767).astype("<i2").view(np.uint8).reshape(len(p), 6)
    data[:, 6:9] = np.round(m / np.linalg.norm(m, axis=1, keepdims=True) * 127).astype(np.int8).view(np.uint8)
    data[:, 9] = np.clip(128 + c * 128 / 0.62, 0, 255).astype(np.uint8)
    data.tofile(sys.argv[1])
    print(f"{len(p)} points, {data.nbytes / 1024:.0f} KiB")


if __name__ == "__main__":
    main()
