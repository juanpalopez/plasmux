#!/usr/bin/env python3
"""Draws the town of plasmux's world. Every picture is made here from scratch; nothing is copied
from a game or an asset pack. make.py turns it into world/art.blood."""

import math
import random

from PIL import Image

W, H = 448, 272
R = random.Random(7)


def h(s):
    return tuple(int(s[i : i + 2], 16) for i in (0, 2, 4))


# Ramps, dark to light. Shadows lean to purple and lights to yellow.
RAMP = {
    "grass": ["1f4a3d", "2c6344", "3d7f47", "559a4a", "7ab552", "a5cc62"],
    "leaf": ["12343a", "1b4d43", "27694a", "3b8650", "5fa653", "93c45c"],
    "pine": ["122c3b", "173f47", "1f554c", "2f6f52", "4b8c57", "78ab5f"],
    "earth": ["5a3d3c", "7d5745", "a37b52", "c49d66", "dcbd82", "eed9a4"],
    "stone": ["2f3148", "494e68", "6b7288", "9099a8", "b7bfc4", "dde1d8"],
    "wood": ["33202c", "4f3034", "74463a", "9a6442", "bd8650", "dcae6c"],
    "water": ["1f3a6e", "28569a", "347ab8", "4fa2cf", "86cbe0", "d3f0ee"],
    "red": ["4a1531", "7a1c38", "a92c3d", "d04a43", "e8795a", "f6b083"],
    "blue": ["20224f", "2c3a7c", "3a5aa8", "5583c8", "86b0e0", "bcd9ee"],
    "gold": ["7a4024", "b0692c", "d9983a", "f4c54a", "fbe07c", "fff6c4"],
    "skin": ["8a4a3e", "c27a58", "e8a978", "f8cfa0"],
    "plaster": ["8d7a78", "b8a590", "dccdae", "f3e8cc"],
    "plum": ["2a1a3e", "43285c", "65407f", "8d60a2", "b98cc4", "e0c0df"],
}
C = {k: [h(x) for x in v] for k, v in RAMP.items()}
INK = h("1c1426")


class P:
    def __init__(s, w, hh, fill=None):
        s.im = Image.new("RGBA", (w, hh), (0, 0, 0, 0) if fill is None else fill + (255,))
        s.p = s.im.load()
        s.w = w
        s.h = hh

    def dot(s, x, y, c):
        x = int(x)
        y = int(y)
        if 0 <= x < s.w and 0 <= y < s.h and c is not None:
            s.p[x, y] = c + (255,)

    def get(s, x, y):
        return s.p[x, y] if 0 <= x < s.w and 0 <= y < s.h else (0, 0, 0, 0)

    def rect(s, x, y, w, hh, c):
        for j in range(hh):
            for i in range(w):
                s.dot(x + i, y + j, c)

    def paste(s, o, x, y):
        for j in range(o.h):
            for i in range(o.w):
                a = o.p[i, j]
                if a[3]:
                    s.dot(x + i, y + j, a[:3])


def noise(seed, cell):
    g = {}

    def v(i, j):
        if (i, j) not in g:
            g[(i, j)] = random.Random(seed * 7919 + i * 104729 + j * 1299709).random()
        return g[(i, j)]

    def f(x, y):
        X = x / cell
        Y = y / cell
        i = math.floor(X)
        j = math.floor(Y)
        a = X - i
        b = Y - j
        a = a * a * (3 - 2 * a)
        b = b * b * (3 - 2 * b)
        return (v(i, j) * (1 - a) + v(i + 1, j) * a) * (1 - b) + (v(i, j + 1) * (1 - a) + v(i + 1, j + 1) * a) * b

    return f


n1, n2, n3 = noise(1, 26), noise(2, 9), noise(3, 5)


def shade(img, x, y, k):
    """Darkens the ground under something: one step down its own ramp."""
    a = img.get(x, y)[:3]
    for r in C.values():
        if a in r:
            img.dot(x, y, r[max(0, r.index(a) - k)])
            return


def shadow(img, cx, cy, rx, ry, k=1):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        for x in range(int(cx - rx), int(cx + rx) + 1):
            if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1:
                shade(img, x, y, k)


# ---- Ground
def seg(px, py, a, b):
    ax, ay = a
    bx, by = b
    dx = bx - ax
    dy = by - ay
    t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy or 1)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


HUB = (224, 150)
ROADS = [
    ((224, 150), (224, 272), 9),
    ((224, 150), (120, 146), 8),
    ((120, 146), (96, 112), 7),
    ((224, 150), (330, 146), 8),
    ((330, 146), (352, 116), 7),
    ((224, 150), (224, 100), 7),
    ((224, 205), (130, 214), 7),
    ((130, 214), (104, 214), 7),
    ((224, 200), (330, 214), 7),
    ((330, 146), (448, 150), 8),
    ((224, 100), (224, 84), 7),
]


def road(x, y):
    w = (n2(x, y) - 0.5) * 5 + (n3(x, y) - 0.5) * 3
    d = min(seg(x, y, a, b) - r for a, b, r in ROADS)
    d = min(d, math.hypot((x - HUB[0]) / 1.45, y - HUB[1]) - 27)
    d = min(d, math.hypot((x - 92) / 1.5, y - 112) - 22, math.hypot((x - 356) / 1.5, y - 114) - 20)
    return d + w * 0.6


def lake(x, y):
    w = (n1(x + 90, y) - 0.5) * 16 + (n2(x, y) - 0.5) * 5
    return min(math.hypot((x - 52) / 1.5, (y - 226)) - 27, math.hypot((x - 14) / 1.2, (y - 262)) - 36) + w * 0.6


def river(x, y):
    cx = 404 + math.sin(y / 22) * 7
    return (abs(x - cx) - 9) + (n3(x, y) - 0.5) * 3 if y > 60 else 99


CLIFF = 58


def cliff_y(x):
    return CLIFF + round((n1(x, 3) - 0.5) * 14) + (0 if not 196 < x < 252 else 0)


def ground():
    g = P(W, H)
    for y in range(H):
        for x in range(W):
            v = n1(x, y) * 0.6 + n2(x, y) * 0.4
            c = C["grass"][3 if v > 0.58 else 2 if v > 0.36 else 2]

            g.dot(x, y, c)
    # Tufts, as small strokes with a light tip
    for _ in range(1500):
        x, y = R.randrange(W), R.randrange(H)
        base = g.get(x, y)[:3]
        i = C["grass"].index(base)
        up = C["grass"][min(5, i + 1)]
        dn = C["grass"][max(0, i - 1)]
        k = R.random()
        if k < 0.5:
            g.dot(x, y, dn)
            g.dot(x + 1, y - 1, up)
            g.dot(x + 2, y, dn)
        elif k < 0.8:
            for q in ((0, 0, dn), (0, -1, up), (2, 0, dn), (2, -2, up), (2, -1, up), (4, 0, dn), (4, -1, up)):
                g.dot(x + q[0], y + q[1], q[2])
        else:
            g.dot(x, y, up)
            g.dot(x + 1, y, up)
    # Roads
    E = C["earth"]
    for y in range(H):
        for x in range(W):
            d = road(x, y)
            if d < 0:
                v = n2(x * 1.3, y * 1.7)
                c = E[4] if v > 0.62 else E[3]
                if d > -1.6:
                    c = E[2]
                elif d > -3 and (x + y) % 2 == 0:
                    c = E[2]
                g.dot(x, y, c)
            elif d < 1.2:
                g.dot(x, y, C["grass"][1])
    for _ in range(420):
        x, y = R.randrange(W), R.randrange(H)
        if road(x, y) < -3:
            g.dot(x, y, E[2])
            g.dot(x + 1, y, E[2])
            g.dot(x, y - 1, E[5])
            g.dot(x + 1, y - 1, E[4])
    # Plaza: worn flagstones
    S = C["stone"]
    for y in range(H):
        for x in range(W):
            d = math.hypot((x - HUB[0]) / 1.45, y - HUB[1])
            if d < 22 + (n3(x, y) - 0.5) * 3:
                row = y // 6
                ox = x + (row % 2) * 5 + int(n1(0, row * 30) * 5)
                edge = y % 6 == 0 or ox % 11 == 0
                v = random.Random(row * 977 + ox // 11).random()
                c = S[4] if v > 0.45 else S[3]
                if y % 6 == 1 or ox % 11 == 1:
                    c = S[5] if v > 0.45 else S[4]
                if edge:
                    c = S[2]
                if d > 20.5 and v > 0.5:
                    continue
                g.dot(x, y, c)
    # Water
    Wt = C["water"]
    for y in range(H):
        for x in range(W):
            for d in (lake(x, y), river(x, y)):
                if d < 0:
                    c = Wt[2] if d < -5 else Wt[3]
                    if d < -14:
                        c = Wt[1] if n2(x, y * 2) < 0.5 else Wt[2]
                    if d > -1.6:
                        c = Wt[5]
                    elif d > -3:
                        c = Wt[4]
                    v = n3(x * 0.6, y * 2.4)
                    if d < -4 and v > 0.8:
                        c = Wt[4] if d > -14 else Wt[3]
                    # The bank above casts a shade
                    if min(lake(x, y - 4), river(x, y - 4)) > 0 and d < -0:
                        c = E[1] if min(lake(x, y - 2), river(x, y - 2)) > 0 else Wt[1]
                    g.dot(x, y, c)
                elif d < 2.2 and g.get(x, y)[:3] in C["grass"]:
                    g.dot(x, y, E[3] if d < 1.2 else C["grass"][1])
    return g


def cliffs(g):
    S = C["stone"]
    G = C["grass"]
    for x in range(W):
        t = cliff_y(x)
        b = t + 26
        for y in range(0, t):
            pass
        for y in range(t, b + 5):
            if 210 <= x <= 238:  # the stair
                continue
            k = y - t
            col = x + int(n2(x, y) * 6)
            v = n2(x * 1.6, y * 0.7)
            c = S[3] if v > 0.6 else S[2] if v > 0.34 else S[1]
            if k < 3:
                c = G[4] if k == 0 else G[3] if k == 1 else G[1]
            elif k == 3 or (k < 6 and col % 5 < 2):
                c = G[1] if col % 5 < 2 else S[4]
            elif k > 21:
                c = S[1] if v > 0.4 else S[0]
            if 26 <= k:
                shade(g, x, y, 1 if k > 28 else 2)
                continue
            if k > 5 and col % 13 == 0:
                c = S[0]
            if k > 5 and col % 13 == 1 and v > 0.4:
                c = S[4]
            if k in (13, 14) and v > 0.5:
                c = S[1] if k == 14 else S[4]
            g.dot(x, y, c)
    # Stair
    for y in range(CLIFF - 8, CLIFF + 32):
        for x in range(211, 238):
            k = (y - CLIFF + 8) % 5
            c = S[4] if k == 0 else S[3] if k < 3 else S[2] if k == 3 else S[1]
            if x in (211, 212, 236, 237):
                c = S[2] if x in (211, 237) else S[5] if k < 2 else S[4]
            g.dot(x, y, c)
    # Waterfall
    Wt = C["water"]
    for y in range(0, 92):
        for x in range(394, 416):
            e = min(x - 394, 415 - x)
            if e < 1 + n3(x, y) * 2:
                continue
            t = cliff_y(404)
            if y < t:
                v = n3(x * 0.8, y * 1.5)
                c = C["earth"][3] if e < 2 else Wt[4] if v > 0.72 or e < 4 else Wt[3] if v > 0.3 else Wt[2]
            else:
                v = (x * 7 + int(n2(x * 3, 0) * 9)) % 5
                c = [Wt[4], Wt[3], Wt[5], Wt[3], Wt[4]][v]
                if y > t + 22:
                    c = Wt[5]
            g.dot(x, y, c)


# ---- Things
def outline(s, c=INK):
    pts = []
    for y in range(s.h):
        for x in range(s.w):
            if s.p[x, y][3] == 0 and any(s.get(x + a, y + b)[3] for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                pts.append((x, y))
    for x, y in pts:
        s.dot(x, y, c)
    return s


def tree(seed, big=True):
    r = random.Random(seed)
    s = P(40, 46)
    L = C["leaf"]
    Wd = C["wood"]
    for y in range(30, 43):
        for x in range(17, 24):
            s.dot(x, y, Wd[3] if x < 19 else Wd[2] if x < 22 else Wd[1])
    for x, y in ((15, 42), (16, 41), (24, 42), (25, 43), (14, 43)):
        s.dot(x, y, Wd[1])
    blobs = [(20, 13, 11), (11, 19, 9), (29, 19, 9), (15, 26, 8), (26, 26, 8), (20, 21, 11)]
    lit = {}
    for bx, by, br in blobs:
        for y in range(by - br, by + br + 1):
            for x in range(bx - br, bx + br + 1):
                d = math.hypot(x - bx, y - by)
                if d <= br + (r.random() - 0.5) * 0.8:
                    l = 1 - ((x - bx) * 0.55 + (y - by) * 0.85) / br * 0.5 - 0.5 * d / br * 0.6
                    lit[(x, y)] = l
    for (x, y), l in lit.items():
        l -= (y - 14) / 60
        i = 4 if l > 1.12 else 3 if l > 0.82 else 2 if l > 0.5 else 1
        s.dot(x, y, L[i])
    # Leaf clusters
    for _ in range(70):
        x, y = r.randrange(4, 36), r.randrange(3, 33)
        if (x, y) in lit:
            c = s.get(x, y)[:3]
            if c in L:
                i = L.index(c)
                for a, b in ((0, 0), (1, 0), (2, 1), (-1, 1)):
                    if (x + a, y + b) in lit:
                        s.dot(x + a, y + b, L[min(5, i + 1)])
                for a, b in ((0, 1), (1, 1), (2, 2)):
                    if (x + a, y + b) in lit:
                        s.dot(x + a, y + b, L[max(1, i - 1)])
    return outline(s, L[0])


def pine(seed):
    s = P(28, 46)
    L = C["pine"]
    Wd = C["wood"]
    for y in range(36, 44):
        for x in range(12, 16):
            s.dot(x, y, Wd[2] if x < 14 else Wd[1])
    for tier, (top, bot, half) in enumerate(((2, 15, 6), (9, 25, 9), (18, 38, 12))[::-1]):
        for y in range(top, bot):
            w = (y - top) / (bot - top) * half
            w += 1 if (y - top) % 4 > 1 else -0.5
            for x in range(int(14 - w), int(14 + w) + 1):
                u = (x - 14) / max(1, w)
                i = 3 if u < -0.35 else 2 if u < 0.35 else 1
                if y > bot - 4:
                    i -= 1
                if (x + y * 2) % 7 == 0 and u < 0.2:
                    i += 1
                s.dot(x, y, L[max(1, i)])
        for x in range(int(14 - half), int(14 + half)):
            if x % 3 == 0:
                s.dot(x, bot, L[1])
    return outline(s, L[0])


def bush(seed):
    r = random.Random(seed)
    s = P(20, 14)
    L = C["leaf"]
    for bx, by, br in ((6, 8, 4.5), (13, 8, 4.5), (10, 6, 5)):
        for y in range(14):
            for x in range(20):
                d = math.hypot(x - bx, y - by)
                if d < br:
                    s.dot(x, y, L[4 if (x - bx) + (y - by) * 1.4 < -2.5 else 3 if (y - by) < 1 else 2])
    for _ in range(5):
        s.dot(r.randrange(4, 16), r.randrange(4, 10), r.choice([C["red"][4], C["gold"][4]]))
    return outline(s, L[0])


def house(w, roof, seed, depth=26, wall=20, sign=None, chimney=True):
    """Seen from the front and a little above. The roof covers the back wall."""
    r = random.Random(seed)
    s = P(w + 12, depth + wall + 16)
    T = C[roof]
    Pl = C["plaster"]
    Wd = C["wood"]
    x0 = 6
    y0 = 12
    # Wall
    for y in range(y0 + depth - 3, y0 + depth + wall):
        for x in range(x0 + 2, x0 + w - 2):
            c = Pl[2] if x < x0 + w * 0.7 else Pl[1]
            if y < y0 + depth + 2:
                c = Pl[0]
            if r.random() < 0.03:
                c = Pl[1]
            s.dot(x, y, c)
    yb = y0 + depth + wall
    for x in range(x0 + 2, x0 + w - 2):
        for k in range(4):
            s.dot(x, yb - 4 + k, C["stone"][3 if (x + k // 2 * 3) % 6 else 1] if k else C["stone"][4])
    for bx in [x0 + 2, x0 + w - 5] + ([x0 + w // 2 - 12, x0 + w // 2 + 9] if w > 50 else []):
        for y in range(y0 + depth, yb - 3):
            s.dot(bx, y, Wd[3])
            s.dot(bx + 1, y, Wd[2])
            s.dot(bx + 2, y, Wd[1])
    for x in range(x0 + 2, x0 + w - 2):
        s.dot(x, y0 + depth + 1, Wd[1])
        s.dot(x, y0 + depth + 2, Wd[2])
    # Door
    dx = x0 + w // 2 - 5
    for y in range(yb - 15, yb):
        for x in range(dx, dx + 10):
            if y == yb - 15 and x in (dx, dx + 9):
                continue
            c = Wd[3] if (x - dx) % 3 else Wd[1]
            if x in (dx, dx + 9) or y < yb - 13:
                c = Wd[1]
            s.dot(x, y, c)
    s.dot(dx + 7, yb - 7, C["gold"][4])
    # Windows glow
    for wx in [x0 + 8, x0 + w - 16] if w > 40 else [x0 + 6]:
        for y in range(yb - 15, yb - 7):
            for x in range(wx, wx + 8):
                e = x in (wx, wx + 7) or y in (yb - 15, yb - 8)
                s.dot(x, y, Wd[1] if e or x == wx + 4 or y == yb - 12 else GLOW if (x + y) % 5 else GLOW2)
        for x in range(wx - 1, wx + 9):
            s.dot(x, yb - 7, Wd[3])
        for x in range(wx, wx + 8):
            s.dot(x, yb - 8 + 0, r.choice([C["red"][3], C["leaf"][3], C["gold"][4]]))
    # Roof: rows of shingles, lighter to the top left
    for y in range(y0 - 4, y0 + depth):
        k = y - (y0 - 4)
        inset = max(0, 3 - k)
        for x in range(x0 - 3 + inset, x0 + w + 3 - inset):
            row = k // 5
            u = (x + (row % 2) * 3) % 6
            i = 3
            if k % 5 == 4:
                i = 1
            elif k % 5 == 0:
                i = 4
            if u == 0 and k % 5 != 0:
                i = 1 if k % 5 == 4 else 2
            if x > x0 + w * 0.72:
                i -= 1
            if k < 2:
                i = 5 if x < x0 + w * 0.6 else 4
            if random.Random(row * 31 + (x + (row % 2) * 3) // 6 * 17 + seed).random() < 0.16 and k % 5 in (1, 2, 3):
                i -= 1
            s.dot(x, y, T[max(0, i)])
    for x in range(x0 - 3, x0 + w + 3):
        s.dot(x, y0 + depth, T[0])
    for y in range(y0 - 1, y0 + depth + 1):
        for q, i in ((x0 - 3, 4), (x0 - 2, 3), (x0 + w + 2, 1), (x0 + w + 1, 2)):
            s.dot(q, y, Wd[i])
    if chimney:
        cx = x0 + w - 14
        for y in range(1, y0 + 5):
            for x in range(cx, cx + 7):
                s.dot(x, y, C["stone"][3 if x < cx + 4 else 2] if y % 3 else C["stone"][1])
        for x in range(cx - 1, cx + 8):
            s.dot(x, 1, C["stone"][5])
            s.dot(x, 2, C["stone"][3])
    return outline(s)


GLOW = h("ffd873")
GLOW2 = h("fff0b0")


def rows(art, key):
    s = P(max(map(len, art)), len(art))
    for y, l in enumerate(art):
        for x, ch in enumerate(l):
            if ch != "." and ch != " ":
                s.dot(x, y, key[ch])
    return s


def fountain():
    s = P(42, 38)
    S = C["stone"]
    Wt = C["water"]

    def disc(cx, cy, rx, ry, c):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            for x in range(int(cx - rx), int(cx + rx) + 1):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1:
                    s.dot(x, y, c(x, y) if callable(c) else c)

    disc(20.5, 27, 18.5, 9, lambda x, y: S[1] if x % 6 == 0 else S[2] if x > 24 else S[3])
    disc(20.5, 23, 18.5, 9, lambda x, y: S[5] if x < 22 else S[4])
    disc(20.5, 23, 15.5, 6.6, S[1])
    disc(20.5, 24, 15, 6, lambda x, y: Wt[4] if (x * 3 + y * 5) % 11 == 0 else Wt[3] if y < 25 else Wt[2])
    for y in range(8, 25):
        for x in range(18, 24):
            s.dot(x, y, S[5] if x < 20 else S[3] if x < 22 else S[2])
    disc(20.5, 11, 8.5, 3.4, lambda x, y: S[3] if x < 24 else S[2])
    disc(20.5, 9.5, 8.5, 3, S[5])
    disc(20.5, 9.8, 6.6, 2, Wt[4])
    # The drop on top
    for y, (a, b) in enumerate(((20, 20), (20, 21), (19, 21), (18, 22), (18, 22), (19, 22), (19, 21))):
        for x in range(a, b + 1):
            s.dot(x, y + 1, C["red"][4] if x < 20 else C["red"][3] if x < 22 else C["red"][2])
    return outline(s)


def lamp():
    s = P(11, 30)
    Wd = C["stone"]
    for y in range(9, 28):
        s.dot(5, y, Wd[2])
        s.dot(6, y, Wd[0])
        s.dot(4, y, Wd[3])
    for x in range(3, 8):
        s.dot(x, 27, Wd[2])
        s.dot(x, 28, Wd[1])
    for y in range(2, 9):
        for x in range(2, 9):
            s.dot(x, y, GLOW2 if 3 < x < 7 and 3 < y < 8 else GLOW)
    for x in range(2, 9):
        s.dot(x, 1, Wd[1])
        s.dot(x, 9, Wd[1])
    for x in range(4, 7):
        s.dot(x, 0, Wd[1])
    return outline(s)


def barrel():
    a = [
        "..444433..",
        ".43333332.",
        "4333333322",
        "1111111111",
        "4433332221",
        "4433332221",
        "4433332221",
        "1111111111",
        "4433332221",
        ".33332221.",
        "..222211..",
    ]
    return outline(pad(rows(a, {str(i): C["wood"][i] for i in range(6)})))


def crate():
    s = P(14, 14)
    Wd = C["wood"]
    for y in range(1, 13):
        for x in range(1, 13):
            c = Wd[4] if y % 4 else Wd[2]
            if x in (1, 2, 11, 12) or y in (1, 2, 11, 12):
                c = Wd[3]
            if abs(x - y) < 1:
                c = Wd[2]
            if y == 1 or x == 1:
                c = Wd[5]
            if y == 12 or x == 12:
                c = Wd[1]
            s.dot(x, y, c)
    return outline(s)


def pad(s, n=1):
    o = P(s.w + 2 * n, s.h + 2 * n)
    o.paste(s, n, n)
    return o


def rock(seed, w=16, hh=12):
    s = P(w, hh)
    S = C["stone"]
    for y in range(1, hh - 1):
        for x in range(1, w - 1):
            d = ((x - w / 2) / (w / 2 - 1.5)) ** 2 + ((y - hh * 0.58) / (hh * 0.45)) ** 2
            if d < 1:
                l = (x - w / 2) / w + (y - hh / 2) / hh
                s.dot(x, y, S[5] if l < -0.42 else S[4] if l < -0.12 else S[3] if l < 0.2 else S[2])
    return outline(s, S[0])


def fence(n):
    s = P(n * 9 + 4, 14)
    Wd = C["wood"]
    for x in range(1, n * 9 + 3):
        s.dot(x, 5, Wd[4])
        s.dot(x, 6, Wd[2])
        s.dot(x, 9, Wd[4])
        s.dot(x, 10, Wd[2])
    for i in range(n + 1):
        for y in range(2, 13):
            s.dot(i * 9 + 1, y, Wd[4])
            s.dot(i * 9 + 2, y, Wd[3])
        s.dot(i * 9 + 1, 1, Wd[5])
        s.dot(i * 9 + 2, 1, Wd[4])
    return outline(s)


def grave(k):
    s = P(14, 17)
    S = C["stone"]
    for y in range(1, 15):
        for x in range(2, 12):
            if y < 4 and abs(x - 6.5) > 2.5 + (y - 1):
                continue
            s.dot(x, y, S[4] if x < 4 or y < 3 else S[3] if x < 10 else S[2])
    for x, y in ((6, 5), (7, 5), (6, 6), (7, 6), (6, 7), (7, 7), (6, 8), (7, 8), (5, 6), (8, 6)):
        s.dot(x, y, S[1])
    for x in range(1, 13):
        s.dot(x, 14, C["grass"][1])
        if x % 2:
            s.dot(x, 13, C["grass"][2])
    return outline(s, S[0])


def well_tent():
    """The healer's tent: red and white."""
    s = P(62, 46)
    R_ = C["red"]
    Pl = C["plaster"]
    for y in range(4, 38):
        w = 4 + (y - 4) * 0.78
        for x in range(int(31 - w), int(31 + w) + 1):
            u = (x - 31) / w
            stripe = int((u + 1) * 3.5) % 2
            c = (R_[3] if u < 0.3 else R_[2]) if stripe else (Pl[3] if u < 0.3 else Pl[2])
            if y > 32:
                c = R_[2] if stripe else Pl[1]
            s.dot(x, y, c)
    for y in range(18, 44):
        w = (y - 14) * 0.36
        for x in range(int(31 - w), int(31 + w) + 1):
            s.dot(x, y, C["plum"][0] if y < 40 else C["plum"][1])
        s.dot(31 - w - 1, y, Pl[3])
        s.dot(31 + w + 1, y, Pl[1])
    for y in range(38, 44):
        for x in range(3, 60):
            if s.get(x, y)[3] == 0 and 5 < x < 57 and abs(x - 31) > 11:
                s.dot(x, y, Pl[2] if x < 38 else Pl[1])
    for x, y in ((31, 0), (31, 1), (31, 2), (31, 3)):
        s.dot(x, y, C["wood"][3])
    for x in range(32, 40):
        for y in range(0, 4):
            s.dot(x, y, R_[3] if (x + y) % 4 else R_[4])
    # A white cross
    for a in range(-3, 4):
        for b in (-1, 0, 1):
            s.dot(31 + a, 13 + b, Pl[3])
            s.dot(31 + b, 13 + a, Pl[3])
    return outline(s)


def tentmat():
    s = P(30, 13)
    for y in range(1, 12):
        for x in range(1, 29):
            s.dot(x, y, C["plaster"][3 if y < 9 else 1] if x < 9 else C["blue"][4 if y == 1 else 3 if y < 9 else 2])
    return outline(s)


def anvil():
    a = [
        "55555555554..",
        ".444444443355",
        ".3333333322..",
        "...33332.....",
        "...33322.....",
        "..4333322....",
        ".444333322...",
    ]
    return outline(pad(rows(a, {str(i): C["stone"][i] for i in range(6)})))


def stump_table():
    a = [
        "...4444445...",
        "..445555544..",
        ".44554455444.",
        ".33444444332.",
        ".23333333221.",
        ".22333332211.",
        "..222222211..",
    ]
    return outline(pad(rows(a, {str(i): C["wood"][i] for i in range(6)})))


def chest():
    a = [
        "..3333333333..",
        ".344444444432.",
        "34444444444432",
        "33333333333322",
        "1111111111111.".replace(".", "1"),
        "ggGgygygGyggGg",
        "1ggyggyggyggg1",
        "22222yy2222221",
        "3444yyyy444432",
        "3444y11y444432",
        "3444yyyy444432",
        "33333333333322",
        "11111111111111",
    ]
    k = {str(i): C["wood"][i] for i in range(6)}
    k.update(g=C["gold"][3], G=C["gold"][5], y=C["gold"][4])
    return outline(pad(rows(a, k)))


def log():
    a = [".5444444444444433.", "544444444444443355", "333333333333332544", "222222222222221433", ".1111111111111122."]
    return outline(pad(rows(a, {str(i): C["wood"][i] for i in range(6)})))


def signpost():
    a = [
        "..............",
        "4444444444443.",
        "4555555555544.",
        "3444444444433.",
        "3333333333322.",
        "......43......",
        "......43......",
        "......43......",
        "......32......",
    ]
    return outline(pad(rows(a, {str(i): C["wood"][i] for i in range(6)})))


def forge_oven():
    s = P(34, 36)
    S = C["stone"]
    for y in range(3, 33):
        half = 8 if y < 10 else 14
        for x in range(17 - half, 17 + half):
            row = y // 4
            u = (x + (row % 2) * 3) % 7
            c = S[4] if x < 17 - half + 4 else S[3] if x < 17 + half - 5 else S[2]
            if y % 4 == 0 or u == 0:
                c = S[1]
            s.dot(x, y, c)
    for y in range(17, 31):
        for x in range(9, 25):
            if y < 20 and abs(x - 16.5) > 4 + (y - 17) * 1.5:
                continue
            t = (y - 17) / 14 + (n3(x * 2, y * 2) - 0.5) * 0.5
            s.dot(
                x,
                y,
                GLOW2
                if t > 0.85
                else GLOW
                if t > 0.62
                else C["red"][4]
                if t > 0.4
                else C["red"][2]
                if t > 0.2
                else C["red"][0],
            )
    for x in range(7, 27):
        s.dot(x, 31, S[5])
    return outline(s)


def awning():
    s = P(46, 30)
    Wd = C["wood"]
    for y in range(12, 29):
        for x in (3, 4, 41, 42):
            s.dot(x, y, Wd[3 if x in (3, 41) else 1])
    for y in range(2, 14):
        for x in range(1 + max(0, 4 - y), 45 - max(0, 4 - y)):
            st = (x // 5) % 2
            c = C["blue"][4 if y < 4 else 3 if y < 10 else 2] if st else C["plaster"][3 if y < 10 else 2]
            if y >= 12 and x % 5 in (0, 4):
                continue
            s.dot(x, y, c)
    for y in range(19, 25):
        for x in range(2, 44):
            s.dot(x, y, Wd[4 if y == 19 else 3 if y < 23 else 2])
    for x, c in zip(range(6, 42, 5), "red gold leaf plum red gold leaf blue".split()):
        for a, b, i in ((0, 0, 4), (1, 0, 3), (0, 1, 3), (1, 1, 2), (-1, 1, 4), (-1, 0, 4), (0, -1, 5)):
            s.dot(x + a, 18 + b - 1, C[c][i])
    return outline(s)


def bridge(g):
    Wd = C["wood"]
    for x in range(384, 424):
        for y in range(138, 163):
            c = Wd[4] if x % 5 not in (0, 4) else Wd[2] if x % 5 == 0 else Wd[3]
            if random.Random(x // 5 * 7 + y // 9).random() < 0.25 and c == Wd[4]:
                c = Wd[3]
            if y in (138, 158):
                c = Wd[5]
            if y in (139, 159):
                c = Wd[3]
            if y in (140, 160):
                c = Wd[1]
            if y > 160:
                c = Wd[0]
            g.dot(x, y, c)
    for x in range(384, 425, 10):
        for y0 in (130, 152):
            for y in range(y0, y0 + 10):
                g.dot(x, y, Wd[4])
                g.dot(x + 1, y, Wd[2])
                g.dot(x - 1, y, INK)
                g.dot(x + 2, y, INK)
            g.dot(x, y0 - 1, INK)
            g.dot(x + 1, y0 - 1, INK)


def main_map():
    g = ground()
    cliffs(g)
    things = []

    def put(s, cx, base, sh=None):
        things.append((base, cx, s, sh))

    r = random.Random(11)
    # Buildings
    put(house(62, "red", 3), 70, 104, (34, 6))
    put(house(46, "plum", 5), 340, 100, (26, 5))
    put(house(54, "blue", 8, sign=1), 272, 112, (30, 6))
    put(house(48, "red", 9, depth=24), 166, 114, (27, 5))
    put(forge_oven(), 108, 104, (16, 4))
    put(awning(), 384, 118, (20, 3))
    put(well_tent(), 336, 206, (30, 5))
    put(fountain(), 224, 160, (21, 8))
    # Trees along the edges, out of everyone's way
    # What a tree must not hide: places where heroes stand or walk, and buildings.
    clear = [
        (36, 60, 130, 160),
        (130, 60, 320, 160),
        (320, 60, 420, 160),
        (70, 176, 142, 238),
        (142, 216, 192, 272),
        (284, 150, 392, 250),
        (206, 160, 244, 272),
        (140, 128, 300, 206),
        (100, 196, 350, 226),
    ]

    def free(x, y):
        for l, t, rr, bb in clear:
            if x + 17 > l and x - 17 < rr and y > t and y - 40 < bb:
                return False
        return min(lake(x, y), river(x, y), lake(x + 10, y - 14), lake(x - 10, y - 14)) > 6 and road(x, y) > 9

    spots = []
    for y in range(18, H + 30, 11):
        for x in range(-4, W + 10, 15):
            X = x + r.randrange(-5, 6)
            Y = y + r.randrange(-4, 5)
            if y < CLIFF - 6:
                if abs(X - 224) < 22 or 384 < X < 424 or Y > cliff_y(max(0, min(W - 1, X))) - 3:
                    continue
                if r.random() < 0.94:
                    spots.append((X, Y))
            elif Y > CLIFF + 44 and free(X, Y) and r.random() < (0.95 if X < 22 or X > 424 or Y > 246 else 0.4):
                spots.append((X, Y))
    trees = [tree(i) for i in range(4)]
    pines = [pine(i) for i in range(3)]
    for X, Y in spots:
        if Y < CLIFF or X > 300 and r.random() < 0.5:
            put(r.choice(pines), X, Y, (9, 3))
        else:
            put(r.choice(trees), X, Y, (13, 4))
    for x, y in ((186, 186), (262, 186), (262, 130), (186, 130), (146, 196), (284, 196)):
        put(lamp(), x, y, (4, 2))
    for x, y in ((134, 112), (143, 114)):
        put(barrel(), x, y, (6, 2))
    for x, y in ((38, 110), (300, 114), (410 - 48, 120)):
        put(crate(), x, y, (7, 2))
    for i, (x, y) in enumerate(((20, 186), (114, 250), (300, 240), (384, 236), (300, 136), (20, 130))):
        put(rock(i, 16 + i % 2 * 6, 12 + i % 2 * 3), x, y, (8, 3))
    for i, (x, y) in enumerate(
        ((150, 132), (196, 216), (252, 224), (300, 124), (26, 112), (20, 150), (276, 252), (388, 190))
    ):
        put(bush(i), x, y, (9, 3))
    put(fence(4), 170, 210)
    put(fence(5), 282, 206 + 24) if 0 else None
    # The old stones, for those who say nothing
    for x, y in ((282, 238), (306, 250), (262, 262)):
        pass
    for i, (x, y) in enumerate(GRAVES):
        put(grave(i), x, y, (7, 2))
    put(log(), 92, 198, (10, 2))
    put(log(), 130, 212, (10, 2))
    put(log(), 98, 232, (10, 2))
    put(signpost(), 250, 212, (4, 1))
    put(chest(), 376 - 6, 150 - 12, (8, 2))
    put(chest(), 340, 138, (8, 2))
    for x, y in ANVILS:
        put(anvil(), x, y, (8, 2))
    for x, y in MATS:
        put(tentmat(), x, y)
    bridge(g)
    for base, cx, s, sh in sorted(things, key=lambda t: (t[0], t[1])):
        if sh:
            shadow(g, cx + 2, base - 1, sh[0], sh[1])
        g.paste(s, cx - s.w // 2, base - s.h + 1)
    # Flowers last, on grass only
    G = set(C["grass"])
    for _ in range(26):
        X, Y = r.randrange(W), r.randrange(CLIFF + 34, H)
        c = C[r.choice(["red", "gold", "plum", "blue"])]
        for _ in range(r.randrange(3, 7)):
            x, y = X + r.randrange(-8, 9), Y + r.randrange(-5, 6)
            if all(g.get(x + a, y + b)[:3] in G for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))):
                g.dot(x, y, C["gold"][5])
                g.dot(x - 1, y, c[4])
                g.dot(x + 1, y, c[4])
                g.dot(x, y - 1, c[4])
                g.dot(x, y + 1, c[3])
    return g


ANVILS = [(64, 120), (96, 120), (60, 140), (92, 142), (124, 136)]
MATS = [(302, 222), (336, 224), (370, 222), (319, 241), (353, 241)]
GRAVES = [(152, 236), (176, 234), (164, 254), (188, 254)]
