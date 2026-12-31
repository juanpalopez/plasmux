#!/usr/bin/env python3
"""Throws nonsense at a built plasmux and fails when its server or holder crashes.

usage: python3 e2e/fuzz.py out/plasmux [--seconds N] [--seed N]

Programs print broken escape sequences, a person mashes keys, drags the mouse and resizes the
window, and clients send damaged frames and commands with odd values. The seed is printed, and
decides every choice. Timing still differs between runs, so a crash prints its last steps too.

Needs only Python's standard library. Uses its own sockets and state, so it never touches a
session you have open.
"""

import argparse
import fcntl
import json
import os
import pty
import random
import select
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import termios
import time

args = argparse.ArgumentParser()
args.add_argument("binary")
args.add_argument("--seconds", type=float, default=30)
args.add_argument("--seed", type=int, default=random.randrange(1_000_000))
args = args.parse_args()

BINARY = os.path.abspath(args.binary)
HOME = tempfile.mkdtemp(prefix="plasmux-fuzz-", dir="/tmp")
os.chmod(HOME, 0o700)
ENV = {k: v for k, v in os.environ.items() if not k.startswith("PLASMUX")}
ENV.update(
    HOME=HOME,
    SHELL="/bin/sh",
    TERM="xterm-256color",
    PLASMUX_SOCKET_DIR=HOME + "/run",
    XDG_STATE_HOME=HOME + "/state",
    XDG_CONFIG_HOME=HOME + "/config",
    # Over SSH plasmux leaves the clipboard of the Mac it runs on alone, and so must this.
    SSH_CONNECTION="test",
)
SOCKET = HOME + "/run/main.sock"
HOLDER = HOME + "/run/main.hold"
rnd = random.Random(args.seed)
steps = []

NUMBERS = [0, 1, 2, 5, 24, 80, 999, 65535, 65536, 2**31, 2**32, 2**63, 2**64]
PREFIX = b"\x02"


def noise(most):
    return bytes(rnd.randrange(256) for _ in range(rnd.randrange(most + 1)))


def control_sequence():
    mark = rnd.choice([b"", b"?", b">", b"="])
    numbers = b";".join(str(rnd.choice(NUMBERS + [rnd.randrange(60)])).encode() for _ in range(rnd.randrange(4)))
    end = bytes([rnd.choice(b"@ABCDEFGHIJKLMPSTXZ`abcdefghlmnpqrstu")])
    return b"\x1b[" + mark + numbers + rnd.choice([b"", b" ", b"$", b"!"]) + end


def system_command():
    code = rnd.choice([0, 2, 4, 7, 8, 10, 11, 52, 133, 7501, 1337])
    body = rnd.choice(
        [noise(30), b"file://h/" + noise(9), b"state=working:msg=" + noise(9), b"state=done:id=" + noise(9), b"c;" + noise(9)]
    )
    return b"\x1b]%d;" % code + body + rnd.choice([b"\x07", b"\x1b\\", b""])


def picture_command():
    """Sends, places or deletes a small picture, with numbers that may be far off."""
    odd = lambda: rnd.choice(NUMBERS) if rnd.random() < 0.2 else rnd.randrange(1, 40)
    what = rnd.choice([b"a=T,f=24,s=2,v=2", b"a=t,f=24,s=2,v=2", b"a=p", b"a=p", b"a=d,d=" + rnd.choice([b"a", b"i", b"I"])])
    keys = b"".join(b",%c=%d" % (rnd.choice(b"xywhXYcrpC"), odd()) for _ in range(rnd.randrange(5)))
    z = rnd.choice([0, 1, -1, -(2**31), 2**31 - 1])
    return b"\x1b_G%s,i=%d,z=%d%s;%s\x1b\\" % (what, rnd.randrange(1, 4), z, keys, b"QUJD" * 4 if b"f=" in what else b"")


def screen_noise():
    """What a broken program, or `cat` of the wrong file, may print."""
    out = b""
    for _ in range(rnd.randrange(5, 300)):
        out += rnd.choice(
            [
                control_sequence,
                control_sequence,
                control_sequence,
                system_command,
                picture_command,
                # Wide, joined and combining characters, and halves of flags.
                lambda: "".join(rnd.choice("日👨\u200d\u0301\ufe0fA🇪Ａ") for _ in range(9)).encode(),
                lambda: noise(20),
                lambda: b"\r\n" * rnd.randrange(40),
                lambda: rnd.choice([b"\x1bP", b"\x1b_G", b"\x1b7", b"\x1b8", b"\x1bM", b"\x1b#8", b"\x1bc"]),
                lambda: rnd.choice([b"\x1b[?1049h", b"\x1b[?1049l", b"\x1b[?2026h", b"\x1b[?1003h", b"\x1b[?1006h"]),
            ]
        )()
    return out


def odd_command():
    """A command that is well formed and makes little sense."""
    names = ["list", "tell", "running", "search", "read", "send", "kill", "rename", "focus", "status", "wait", "theme", "keys", "nonsense", ""]
    text = rnd.choice(["", "x", "日👨\u200d" * 9, "\x1b[2J\x00", "a" * 5000, "prefix ctrl-b\nq zoom\nzz\n"])
    return json.dumps(
        {
            "version": rnd.choice([1, 1, 1, 1, 0, 2**32 - 1]),
            "cmd": rnd.choice(names),
            "pane": rnd.choice([0, 1, 2, 3, 4, 2**63, -1, "x"]) if rnd.random() < 0.3 else rnd.randrange(12),
            "text": text,
            "state": rnd.choice(["working", "blocked", "done", "clear", "no", ""]),
            "place": rnd.choice(["", "exit", "all", "text", "state", "no"]),
            "lines": rnd.choice(NUMBERS),
            "enter": rnd.random() < 0.5,
        }
    ).encode()


class Person:
    """Someone at a terminal with plasmux open, who may be a cat."""

    def __init__(self):
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            time.sleep(0.05)
            # Shells get some of the nonsense, and may write files where they are.
            os.chdir(HOME)
            os.execve(BINARY, [BINARY], ENV)
        self.resize(30, 120)
        # Says that it shows pictures, before it is asked.
        self.type(b"\x1b_Gi=31337;OK\x1b\\")

    def resize(self, rows, cols):
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, min(cols * 10, 65535), min(rows * 20, 65535)))

    def type(self, data):
        try:
            os.write(self.fd, data)
        except OSError:
            pass

    def read(self, seconds):
        """What plasmux drew, and whether it is still open."""
        out = b""
        while len(out) < 4_000_000 and select.select([self.fd], [], [], seconds)[0]:
            try:
                data = os.read(self.fd, 65536)
            except OSError:
                data = b""
            if not data:
                return out, False
            out += data
        return out, True

    def leave(self):
        os.close(self.fd)
        os.waitpid(self.pid, 0)


def answers(path):
    """The process that answers on a socket, or 0."""
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(5)
        try:
            s.connect(path)
            if sys.platform == "darwin":
                return struct.unpack("i", s.getsockopt(0, 2, 4))[0]  # SOL_LOCAL, LOCAL_PEERPID
            return struct.unpack("3i", s.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[0]
        except OSError:
            return 0


def both():
    """The server and the holder."""
    return answers(SOCKET), answers(HOLDER)


def both_started():
    end = time.monotonic() + 5
    while not all(pids := both()):
        if time.monotonic() > end:
            crashed(f"the server and the holder did not start: {pids}")
        time.sleep(0.05)
    return pids


def print_noise():
    path = f"{HOME}/noise{len(steps) % 20}"
    with open(path, "wb") as f:
        f.write(screen_noise())
    where = rnd.choice(["--tab", "--right", "--down"])
    then = rnd.choice([0, 0.2, 3])
    command = [BINARY, "new", where, "--", "sh", "-c", f"cat {path}; sleep {then}"]
    subprocess.run(command, env=ENV, capture_output=True, timeout=20)
    return where


def press_keys():
    after_prefix = [bytes([c]) for c in b'cnp%"o;z!{}bw?[Ta1&x,'] + [
        b"\x1b[1;5C", b"\x1b[1;5A", b"\x1b[A", b"\x1b[D", b"xy", b"&y", b",ab\r", b"w/a\r", b"wj\r", b"W", b"Wlja\r", b"[/x\rv G$y",
    ]  # fmt: skip
    keys = noise(12) if rnd.random() < 0.2 else PREFIX + rnd.choice(after_prefix)
    person.type(keys)
    return keys


def move_mouse():
    button = rnd.choice([0, 0, 1, 2, 32, 64, 65, 35])
    event = b"\x1b[<%d;%d;%d" % (button, rnd.randrange(1, 240), rnd.randrange(1, 80)) + rnd.choice([b"M", b"M", b"m"])
    person.type(event)
    return event


def resize():
    size = rnd.choice([1, 2, 3, 5, 24, 60, 100]), rnd.choice([1, 2, 5, 30, 63, 64, 80, 120, 300])
    person.resize(*size)
    return size


def send_frame():
    kind, body = (7, odd_command()) if rnd.random() < 0.5 else (rnd.choice([1, 2, 3, 4, 5, 6, 7, 8, 64, 65, 255]), noise(60))
    length = rnd.choice([len(body)] * 5 + [len(body) + 1, max(0, len(body) - 1), 0, 2**24 + 1, 2**32 - 1])
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(0.05)
        try:
            s.connect(SOCKET)
            s.sendall(struct.pack("<IB", length, kind) + body)
            s.recv(100)
        except OSError:
            pass
    return kind, length, body[:200]


def call_holder():
    """A damaged or senseless frame. Never a right greeting, which would make this the server."""
    kind = rnd.choice([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 255])
    body = b"\xff" * 2 + noise(60)
    length = rnd.choice([len(body) + 9] * 5 + [len(body) + 10, 0, 1, 8, 2**24 + 1, 2**32 - 1])
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(0.05)
        try:
            s.connect(HOLDER)
            s.sendall(struct.pack("<IBQ", length, kind, rnd.choice(NUMBERS[:-1])) + body)
            s.recv(100)
        except OSError:
            pass
    return kind, length, body


def crashed(why):
    print(f"CRASH: {why}\nseed {args.seed}, after {len(steps)} steps, the last of them:")
    for step in steps[-12:]:
        print("  ", step)
    log = HOME + "/state/plasmux/main.log"
    if os.path.exists(log):
        with open(log, errors="replace") as f:
            print("server log:", f.read()[-3000:])
    print("what the programs printed is in", HOME)
    subprocess.run([BINARY, "stop"], env=ENV, capture_output=True)
    sys.exit(1)


person = Person()
person.read(0.8)
running = both_started()
ends = 0
finish = time.monotonic() + args.seconds
while time.monotonic() < finish:
    act = rnd.choice([print_noise] * 4 + [press_keys] * 4 + [move_mouse] * 2 + [resize, send_frame, send_frame, call_holder])
    try:
        steps.append((act.__name__, act()))
    except subprocess.TimeoutExpired:
        crashed("a command got no answer for 20 seconds")
    drawn, still_open = person.read(0.01)
    if still_open and len(steps) % 25 != 0:
        continue
    if not still_open:
        # Closing the last pane ends the session, which is not a crash.
        person.leave()
        if b" ended]" not in drawn[-200:] and b"detached from" not in drawn[-200:]:
            crashed("the screen closed: " + repr(drawn[-300:]))
        ends += 1
        person = Person()
        person.read(0.5)
        running = both_started()
    elif (now := both()) != running:
        # It may have ended a moment ago, with the screen about to close.
        drawn, still_open = person.read(0.5)
        if still_open:
            crashed(f"the server and the holder were {running} and are {now}")
        person.leave()
        if b" ended]" not in drawn[-200:]:
            crashed("the server is gone: " + repr(drawn[-300:]))
        person = Person()
        person.read(0.5)
        running = both_started()

subprocess.run([BINARY, "stop"], env=ENV, capture_output=True)
person.leave()
shutil.rmtree(HOME, ignore_errors=True)
print(f"no crash in {len(steps)} steps, seed {args.seed}, {ends} sessions ended and begun again")
