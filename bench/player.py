#!/usr/bin/env python3
"""Plays a recorded agent session in a terminal at a steady pace, over and over.

usage: python3 bench/player.py RECORDING FRAMES_PER_SECOND NUMBER

NUMBER tells several players apart: each starts at another place in the recording.
"""

import sys
import termios
import time

# What an agent writes before each frame, so that the terminal draws it in one go.
FRAME = b"\x1b[?2026h"


def main():
    path, pace, number = sys.argv[1], float(sys.argv[2]), int(sys.argv[3])
    with open(path, "rb") as f:
        first, *rest = f.read().split(FRAME)
    frames = [FRAME + r for r in rest]
    # Without echo, as a full-screen program runs, so that answers from the terminal are not printed.
    mode = termios.tcgetattr(0)
    mode[3] &= ~(termios.ECHO | termios.ICANON)
    termios.tcsetattr(0, termios.TCSANOW, mode)
    out = sys.stdout.buffer
    out.write(first)
    at = number * 60
    due = time.monotonic() + number * 0.007
    while True:
        out.write(frames[at % len(frames)])
        out.flush()
        at += 1
        due += 1 / pace
        time.sleep(max(0, due - time.monotonic()))


if __name__ == "__main__":
    main()
