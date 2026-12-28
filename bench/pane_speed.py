#!/usr/bin/env python3
"""Times opening a pane in two or more builds of plasmux, taking turns.

usage: python3 bench/pane_speed.py before=out/a after=out/b [--runs 200]

"open" is `plasmux new -- true` until it returns, "ended" is that and `plasmux wait --exit`. Both
include starting the command itself. The second table is with a long history in the server, because
a program that starts another by copying itself pays for its own memory.
"""
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time


class Build:
    def __init__(self, name, binary):
        self.name, self.home = name, tempfile.mkdtemp(prefix="plasmux-ps-", dir="/tmp")
        os.chmod(self.home, 0o700)
        self.binary = shutil.copy(binary, self.home + "/plasmux")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("PLASMUX")}
        self.env.update(HOME=self.home, SHELL="/bin/sh", PLASMUX_SOCKET_DIR=self.home + "/run",
                        XDG_STATE_HOME=self.home + "/state", XDG_CONFIG_HOME=self.home + "/config")
        self.keep = self.run("new", "--", "sh", "-c", "exec sleep 100000").strip()

    def run(self, *args):
        p = subprocess.run([self.binary, *args], env=self.env, cwd=self.home, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=120)
        if p.returncode != 0:
            sys.exit(f"{self.name}: {args}: exit {p.returncode}: {p.stdout}{p.stderr}")
        return p.stdout

    def once(self):
        start = time.perf_counter()
        pane = self.run("new", "--", "true").strip()
        opened = time.perf_counter()
        self.run("wait", pane, "--exit", "--timeout", "20")
        return (opened - start) * 1000, (time.perf_counter() - start) * 1000

    def fill(self):
        line = "x" * 60
        for _ in range(8):
            pane = self.run("new", "--", "sh", "-c", f"i=0; while [ $i -lt 20000 ]; do echo $i {line}; i=$((i+1)); done; echo FULL; exec sleep 100000").strip()
            self.run("wait", pane, "--text", "FULL", "--timeout", "100")


def table(title, builds, runs):
    times = {b.name: [] for b in builds}
    for i in range(runs + 10):
        for b in builds if i % 2 else builds[::-1]:
            t = b.once()
            if i >= 10:
                times[b.name].append(t)
    print(f"\n{title}, {runs} runs each, ms")
    print(f"{'':10}{'open median':>13}{'p95':>8}{'ended median':>14}{'p95':>8}")
    for name, ts in times.items():
        cells = []
        for column in zip(*ts):
            cells += [statistics.median(column), sorted(column)[int(len(column) * 0.95)]]
        print(f"{name:10}{cells[0]:13.2f}{cells[1]:8.2f}{cells[2]:14.2f}{cells[3]:8.2f}")
    sys.stdout.flush()


def main():
    args = sys.argv[1:]
    runs = 200
    if "--runs" in args:
        i = args.index("--runs")
        runs = int(args[i + 1])
        del args[i:i + 2]
    print(platform.platform(), platform.machine(), f"{os.cpu_count()} cores")
    builds = [Build(*a.split("=", 1)) for a in args]
    try:
        table("New session", builds, runs)
        for b in builds:
            b.fill()
        table("With 160,000 lines printed before", builds, runs)
    finally:
        for b in builds:
            subprocess.run([b.binary, "stop"], env=b.env, capture_output=True)
            shutil.rmtree(b.home, ignore_errors=True)


main()
