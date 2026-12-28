#!/usr/bin/env python3
"""Runs many printing panes for a long time and fails when plasmux grows, loses one or crashes.

usage: python3 e2e/soak.py out/plasmux [--hours H] [--panes N] [--rate LINES] [--every SECONDS]

Every pane prints numbered lines of made-up output, one window stays open on them, and one more pane
opens and closes at each sample. Each sample is printed as a line of JSON. Memory is judged only once
every history is full, by comparing the first samples after that with the last ones.

Needs only Python's standard library. Uses its own sockets and state, so it never touches a
session you have open.
"""

import argparse
import fcntl
import json
import os
import platform
import pty
import re
import shutil
import signal
import socket
import statistics
import struct
import subprocess
import sys
import tempfile
import termios
import threading
import time

args = argparse.ArgumentParser()
args.add_argument("binary")
args.add_argument("--hours", type=float, default=24)
args.add_argument("--panes", type=int, default=100)
args.add_argument("--rate", type=int, default=40, help="lines a second from each pane")
args.add_argument("--every", type=float, default=60, help="seconds between samples")
args = args.parse_args()

HISTORY = 10_000
GROWTH = 1.05

HOME = tempfile.mkdtemp(prefix="plasmux-soak-", dir="/tmp")
os.chmod(HOME, 0o700)
# A copy, so that a build during a long run changes nothing here.
BINARY = shutil.copy(os.path.abspath(args.binary), HOME + "/plasmux")
ENV = {k: v for k, v in os.environ.items() if not k.startswith("PLASMUX")}
ENV.update(
    HOME=HOME,
    SHELL="/bin/sh",
    TERM="xterm-256color",
    PLASMUX_SOCKET_DIR=HOME + "/run",
    XDG_STATE_HOME=HOME + "/state",
    XDG_CONFIG_HOME=HOME + "/config",
)

# Words differ from pane to pane, or packed histories would look smaller than they are.
PRINTER = """
import random, sys, time
rnd = random.Random(int(sys.argv[1]))
rate = int(sys.argv[2])
letters = "abcdefghijklmnopqrstuvwxyz_/."
words = ["".join(rnd.choice(letters) for _ in range(rnd.randrange(2, 12))) for _ in range(3000)]
burst = max(1, rate // 4)
n = 0
due = time.monotonic()
while True:
    out = []
    for _ in range(burst):
        n += 1
        text = " ".join(rnd.choice(words) for _ in range(rnd.randrange(3, 14)))
        out.append(f"\\x1b[{rnd.randrange(31, 37)}m{rnd.choice(['ok', 'FAIL', 'info', 'warn'])}\\x1b[0m #{n} {text}\\n")
    sys.stdout.write("".join(out))
    sys.stdout.flush()
    due += burst / rate
    time.sleep(max(0, due - time.monotonic()))
"""


def run(*command):
    done = subprocess.run([BINARY, *command], env=ENV, capture_output=True, text=True, timeout=60)
    if done.returncode != 0:
        raise SystemExit(f"plasmux {' '.join(command)} failed: {done.stderr.strip()}")
    return done.stdout


def answers(path):
    """The process that answers on a socket."""
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(5)
        s.connect(path)
        if sys.platform == "darwin":
            return struct.unpack("i", s.getsockopt(0, 2, 4))[0]  # SOL_LOCAL, LOCAL_PEERPID
        return struct.unpack("3i", s.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[0]


def both():
    return answers(HOME + "/run/main.sock"), answers(HOME + "/run/main.hold")


def usage(pid):
    """Resident memory in MB and processor seconds."""
    out = subprocess.run(["ps", "-o", "rss=,time=", "-p", str(pid)], capture_output=True, text=True).stdout.split()
    if len(out) != 2:
        raise SystemExit(f"process {pid} has gone")
    days, _, clock = out[1].rpartition("-")
    seconds = 0.0
    for part in clock.split(":"):
        seconds = seconds * 60 + float(part)
    seconds += int(days or 0) * 86400
    if sys.platform != "darwin":
        # Here `ps` gives whole seconds only.
        with open(f"/proc/{pid}/stat") as f:
            ticks = f.read().rpartition(")")[2].split()
        seconds = (int(ticks[11]) + int(ticks[12])) / os.sysconf("SC_CLK_TCK")
    return int(out[0]) / 1024, seconds


def open_files(pid):
    if sys.platform == "darwin":
        listed = subprocess.run(["lsof", "-nP", "-p", str(pid)], capture_output=True, text=True).stdout
        return sum(1 for line in listed.splitlines() if re.search(r"\s\d+[a-zA-Z]*\s", line[:60]))
    return len(os.listdir(f"/proc/{pid}/fd"))


def attach():
    pid, fd = pty.fork()
    if pid == 0:
        time.sleep(0.2)
        os.execve(BINARY, [BINARY], ENV)
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 180, 0, 0))

    def read():
        while True:
            try:
                if not os.read(fd, 65536):
                    return
            except OSError:
                return

    threading.Thread(target=read, daemon=True).start()
    return pid


def last_line(pane):
    found = re.findall(r"#(\d+) ", run("read", str(pane), "--lines", "60"))
    return int(found[-1]) if found else 0


def panes():
    return {p["id"] for p in json.loads(run("list", "--json"))}


def main():
    with open(HOME + "/printer.py", "w") as f:
        f.write(PRINTER)
    print(json.dumps({"version": run("--version").strip(), "system": platform.platform(), "machine": platform.machine(),
                      "panes": args.panes, "rate": args.rate, "hours": args.hours}), flush=True)
    for i in range(args.panes):
        run("new", "--", sys.executable, HOME + "/printer.py", str(i), str(args.rate))
    window = attach()
    first = panes()
    server, holder = both()
    start = time.monotonic()
    full = HISTORY / args.rate * 1.25
    end = args.hours * 3600
    if end < full + 6 * args.every:
        print(f"note: too short to judge memory, which needs {(full + 6 * args.every) / 3600:.1f} hours", flush=True)
    samples = []
    before = {pane: 0 for pane in first}
    cpu, at = usage(server)[1], start
    while time.monotonic() - start < end:
        time.sleep(min(args.every, max(0.0, end - (time.monotonic() - start))))
        now = time.monotonic()
        if both() != (server, holder):
            raise SystemExit(f"a process was replaced after {now - start:.0f} s, so one of them crashed")
        run("new", "--", "true")
        asked = time.monotonic()
        there = panes()
        answer = time.monotonic() - asked
        if not first <= there:
            raise SystemExit(f"lost panes {sorted(first - there)} after {now - start:.0f} s")
        if os.waitpid(window, os.WNOHANG) != (0, 0):
            raise SystemExit(f"the window closed after {now - start:.0f} s")
        # One pane a sample, in turn: reading them all would be the biggest load here.
        turn = sorted(first)[len(samples) % len(first)]
        printed = last_line(turn)
        if printed <= before[turn]:
            raise SystemExit(f"pane {turn} stopped at line {printed}")
        before[turn] = printed
        memory, used = usage(server)
        sample = {
            "seconds": round(now - start),
            "server_mb": round(memory, 1),
            "holder_mb": round(usage(holder)[0], 1),
            "cpu_percent": round((used - cpu) / (now - at) * 100, 1),
            "files": open_files(server),
            "list_ms": round(answer * 1000),
        }
        cpu, at = used, now
        samples.append(sample)
        print(json.dumps(sample), flush=True)
    settled = [s for s in samples if s["seconds"] >= full]
    if len(settled) >= 6:
        third = len(settled) // 3
        for what in ("server_mb", "holder_mb", "files"):
            early = statistics.median(s[what] for s in settled[:third])
            late = statistics.median(s[what] for s in settled[-third:])
            print(f"{what}: {early} once full, {late} at the end", flush=True)
            if late > early * GROWTH + 1:
                raise SystemExit(f"{what} grew")
    else:
        print("memory not judged")
    print(f"ok: {len(first)} panes for {(time.monotonic() - start) / 3600:.2f} hours, none lost, no crash")


# So that a run that someone ends still closes its session.
signal.signal(signal.SIGTERM, lambda *_: sys.exit("ended early"))
try:
    main()
finally:
    subprocess.run([BINARY, "stop"], env=ENV, capture_output=True, timeout=30)
    shutil.rmtree(HOME, ignore_errors=True)
