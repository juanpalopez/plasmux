#!/usr/bin/env python3
"""Writes world/art.blood, the pictures of `plasmux world`.

usage: python3 tools/world/make.py [PICTURE.png]

Needs Pillow. With a file name it also saves the town there, to look at.
"""

import base64
import os
import sys
import zlib

from effects import E, K
from heroes import (
    BACK,
    BACK_A,
    BACK_B,
    CHEER,
    FRONT,
    FRONT_A,
    FRONT_B,
    HEADS,
    LIFT,
    REACH,
    SIDE,
    SIDE_A,
    SIDE_B,
    SIT,
)
from town import RAMP, C, H, W, h, main_map

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "world", "art.blood")


def number(c):
    return f"0x{c[0]:02x}{c[1]:02x}{c[2]:02x}"


def wrap(items, size):
    lines, line = [], ""
    for item in items:
        if len(line) + len(item) > size:
            lines.append(line.rstrip())
            line = ""
        line += item
    return lines + [line.rstrip()]


def town(name, about, pixels):
    seen = sorted(set(pixels))
    assert len(seen) <= 256
    packed = zlib.compressobj(9, zlib.DEFLATED, -15)
    body = packed.compress(bytes(seen.index(c) for c in pixels)) + packed.flush()
    colors = "\n".join("    " + line for line in wrap([number(c) + ", " for c in seen], 96))
    return (
        f"/// {about}\npub const {name}_COLORS: [u32; {len(seen)}] = [\n{colors}\n]\n"
        f"/// A byte for each pixel, packed with DEFLATE.\n"
        f'pub const {name}: str = "{base64.b64encode(body).decode()}"\n'
    )


def picture(rows):
    return "[" + ", ".join(f'"{r}"' for r in rows) + "]"


def table(name, about, rows, width):
    for r in rows:
        assert len(r) == width, (name, r)
    lines = "".join(f'    "{r}",\n' for r in rows)
    return f"/// {about}\npub const {name}: [str; {len(rows)}] = [\n{lines}]\n"


def main():
    image = main_map().im.convert("RGB")
    px = image.load()
    day = [px[x, y] for y in range(H) for x in range(W)]
    if len(sys.argv) > 1:
        image.save(sys.argv[1])
    out = [
        "/// The pictures of `plasmux world`. Made by tools/world/make.py: change that, not this.\nnamespace plasmux\n",
        f"pub const TOWN_W: u64 = {W}\npub const TOWN_H: u64 = {H}\n",
        town("TOWN", "The town by day: its colours, and then its pixels.", day),
    ]
    ramps = ", ".join(
        f"[{', '.join(number(h(v)) for v in RAMP[n])}]" for n in ("red", "blue", "gold", "leaf", "plum", "earth")
    )
    out.append(f"/// What hats and coats are dyed with, dark to light.\npub const DYES: [[u32; 6]; 6] = [{ramps}]\n")
    skin = dict(
        s=C["skin"][2], S=C["skin"][1], k=h("1c1426"), w=h("f4f1e8"), W=h("c3c3cf"),
        M=C["stone"][5], m=C["stone"][4], n=C["stone"][2], N=C["stone"][1], e=C["gold"][4],
        y=C["gold"][3], Y=C["gold"][2], o=C["wood"][3], O=C["wood"][1], p=C["wood"][1], b=C["wood"][3], B=C["wood"][0],
    )  # fmt: skip
    for name, about, key in (
        ("HERO_INKS", "What the letters of a hero stand for, other than what is dyed.", skin),
        ("EFFECT_INKS", "What the letters of the effects stand for.", K),
    ):
        pairs = ", ".join(f"({ord(c)}, {number(v)})" for c, v in key.items())
        out.append(f"/// {about}\npub const {name}: [(u8, u32); {len(key)}] = [{pairs}]\n")
    for name, (front, side) in HEADS.items():
        out.append(table(f"{name.upper()}_FRONT", f"The {name}'s head, from the front and from the side.", front, 14))
        out.append(table(f"{name.upper()}_SIDE", "And from the side.", side, 14))
    poses = dict(
        FRONT=FRONT, FRONT_A=FRONT_A, FRONT_B=FRONT_B, BACK=BACK, BACK_A=BACK_A, BACK_B=BACK_B, SIDE=SIDE,
        SIDE_A=SIDE_A, SIDE_B=SIDE_B, REACH=REACH, LIFT=LIFT, CHEER=CHEER, SIT=SIT,
    )  # fmt: skip
    for name, rows in poses.items():
        out.append(table(f"BODY_{name}", f"A body, {name.lower().replace('_', ' ')}.", rows, 14))
    for name, rows in E.items():
        out.append(table(name.upper(), f"An effect: {name.replace('_', ' ')}.", rows, len(rows[0])))
    with open(OUT, "w") as f:
        f.write("\n".join(out))


main()
