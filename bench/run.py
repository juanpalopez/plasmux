#!/usr/bin/env python3
"""Measures plasmux and other terminal multiplexers the same way and prints one table.

usage: python3 bench/run.py plasmux=out/plasmux tmux=tmux [--rounds 3] [--json results.json]

Needs Linux and only Python's standard library. bench/README.md explains each number. Every
program runs in a new, empty home folder, so it never touches a session you have open.
"""

import argparse
import collections
import fcntl
import gzip
import json
import os
import platform
import pty
import random
import re
import select
import shutil
import signal
import statistics
import struct
import subprocess
import sys
import tempfile
import termios
import time

COLS, ROWS = 160, 45
HISTORY = 10_000
IDLE_SECONDS = 5
# Some programs tidy up a few seconds after the last output; wait for that before calling them idle.
CALM_SECONDS = 8
KEYS = 200
BULK_MB = 64
# How often the 1.8 MB recording of an agent is played in one go.
AGENT_TIMES = 20
# Agents that work at the same time, the frames each draws per second, and how long to watch them. The
# recording has 678 frames, so they play all of it once.
AGENTS = 8
AGENT_PACE = 20
AGENT_SECONDS = 34
COMMANDS = 40
HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, "samples")
PYTHON = os.path.realpath(sys.executable)
# In no escape sequence that a multiplexer sends and nowhere else on the screen, so that seeing one
# means that it was just drawn.
MARKS = b"W&%!"
# The recorded agent uses all of those, but never this one.
AGENT_MARKS = b"^"
# Longer than any program here takes to draw that the line was rubbed out.
RUB_OUT = 0.15


def now():
    return time.perf_counter()


def count(text):
    return len(text.rstrip().splitlines())


class Program:
    """How to drive one program. `env` holds a private home folder."""

    def __init__(self, path, env):
        self.path, self.env = path, env

    def run(self, *args):
        """Gives a command and returns what it printed. A command that fails must not go unseen."""
        done = subprocess.run(
            [self.path, *args], env=self.env, capture_output=True, text=True, timeout=20
        )
        if done.returncode:
            raise RuntimeError(f"{' '.join(args)}: {done.stderr.strip() or done.stdout.strip()}")
        return done.stdout

    def version(self):
        return self.run("--version").split("\n")[0].strip()

    def deepen(self):
        """Makes room for HISTORY lines in the first pane, where that is not done by a setting."""


class Plasmux(Program):
    def attach(self):
        return [self.path]

    def tab(self):
        self.run("new", "--tab")

    def beside(self, script):
        self.run("new", "--right", "--", "sh", "-c", script)

    def behind(self, script):
        self.run("new", "--tab", "--", "sh", "-c", script)
        self.run("focus", "1")

    def look(self):
        return self.run("read", "1")

    def write(self, text):
        self.run("send", "1", text)

    def lines(self):
        return count(self.run("read", "1", "--lines", str(2 * HISTORY)))

    def stop(self):
        self.run("stop")


class Tmux(Program):
    def __init__(self, path, env):
        super().__init__(path, env)
        # tmux keeps 2,000 lines unless told otherwise, and drops a tenth each time it is full.
        with open(env["HOME"] + "/.tmux.conf", "w") as f:
            f.write(f"set -g history-limit {HISTORY + 1000}\n")

    def version(self):
        return self.run("-V").strip()

    def attach(self):
        return [self.path]

    def tab(self):
        self.run("new-window", "-d")

    def beside(self, script):
        self.run("split-window", "-h", "-d", script)

    def behind(self, script):
        self.run("new-window", "-d", script)

    def look(self):
        return self.run("capture-pane", "-p", "-t", "0.0")

    def write(self, text):
        self.run("send-keys", "-t", "0.0", text)

    def lines(self):
        return count(self.run("capture-pane", "-p", "-S", "-"))

    def stop(self):
        self.run("kill-server")


class GnuScreen(Program):
    def __init__(self, path, env):
        super().__init__(path, env)
        self.file = env["HOME"] + "/copy.txt"
        env["SCREENDIR"] = env["HOME"] + "/screens"
        os.makedirs(env["SCREENDIR"], mode=0o700, exist_ok=True)
        with open(env["HOME"] + "/.screenrc", "w") as f:
            # No page about its license over the prompt.
            f.write("startup_message off\n")

    def tell(self, *args):
        self.run("-S", "bench", *args)

    def attach(self):
        return [self.path, "-S", "bench"]

    def tab(self):
        self.tell("-X", "screen")
        self.tell("-X", "select", "0")

    def beside(self, script):
        self.tell("-X", "split", "-v")
        self.tell("-X", "focus")
        self.tell("-X", "screen", "sh", "-c", script)
        self.tell("-X", "focus")

    def behind(self, script):
        self.tell("-X", "screen", "sh", "-c", script)
        self.tell("-X", "select", "0")

    def deepen(self):
        # It keeps 100 lines unless told otherwise, and sets the memory for all of them aside at once. As a
        # setting for every window, this would count against it in the tests that need no history.
        self.tell("-p", "0", "-X", "scrollback", str(HISTORY + 1000))

    def copy(self, *how):
        """It copies a screen only to a file, and may still be writing when the command returns."""
        if os.path.exists(self.file):
            os.unlink(self.file)
        self.tell("-p", "0", "-X", "hardcopy", *how, self.file)
        end = now() + 5
        while now() < end:
            if os.path.exists(self.file):
                with open(self.file, encoding="utf-8", errors="replace") as f:
                    text = f.read()
                if text.count("\n") >= ROWS - 2:
                    return text
            time.sleep(0.0001)
        raise TimeoutError("no copy of the screen came")

    def look(self):
        return self.copy()

    def write(self, text):
        # It reads ^X as a control key.
        self.tell("-p", "0", "-X", "stuff", text.replace("^", "\\^"))

    def lines(self):
        self.copy("-h")
        # A long copy takes longer than the first look at it.
        time.sleep(1)
        with open(self.file, encoding="utf-8", errors="replace") as f:
            return count(f.read())

    def stop(self):
        self.tell("-X", "quit")


class Herdr(Program):
    def __init__(self, path, env):
        super().__init__(path, env)
        os.makedirs(env["HOME"] + "/.config/herdr", exist_ok=True)
        with open(env["HOME"] + "/.config/herdr/config.toml", "w") as f:
            # No welcome screen over the prompt, and no network during the test.
            f.write("onboarding = false\n[update]\nversion_check = false\nmanifest_check = false\n")
            # It limits history by bytes. Its default does not hold 10,000 lines.
            f.write("[advanced]\nscrollback_limit_bytes = 100000000\n")

    def attach(self):
        return [self.path]

    def tab(self):
        self.run("tab", "create", "--no-focus")

    def beside(self, script):
        made = json.loads(self.run("pane", "split", "--direction", "right", "--no-focus"))
        self.run("pane", "run", made["result"]["pane"]["pane_id"], script)

    def behind(self, script):
        made = json.loads(self.run("tab", "create", "--no-focus"))["result"]
        self.run("pane", "run", made["root_pane"]["pane_id"], script)

    def first(self):
        """The name of the first pane, looked up once."""
        if not hasattr(self, "pane"):
            self.pane = json.loads(self.run("pane", "list"))["result"]["panes"][0]["pane_id"]
        return self.pane

    def look(self):
        return self.run("pane", "read", self.first(), "--source", "visible")

    def write(self, text):
        self.run("pane", "send-text", self.first(), text)

    def lines(self):
        # It prints at most 1,000 lines at once, but says how far back one can scroll.
        scroll = json.loads(self.run("pane", "list"))["result"]["panes"][0]["scroll"]
        return scroll["max_offset_from_bottom"] + scroll["viewport_rows"]

    def stop(self):
        self.run("server", "stop")


class Zellij(Program):
    def __init__(self, path, env):
        super().__init__(path, env)
        os.makedirs(env["HOME"] + "/.config/zellij", exist_ok=True)
        with open(env["HOME"] + "/.config/zellij/config.kdl", "w") as f:
            # No first-run questions or tips over the prompt.
            f.write("show_startup_tips false\nshow_release_notes false\n")

    def attach(self):
        return [self.path, "--session", "bench"]

    def tab(self):
        self.run("--session", "bench", "action", "new-tab", "--no-focus")

    def beside(self, script):
        self.run(
            "--session", "bench", "action", "new-pane", "--direction", "right", "--no-focus", "--", "sh", "-c", script
        )

    def behind(self, script):
        self.run("--session", "bench", "action", "new-tab", "--no-focus", "--", "sh", "-c", script)

    def look(self):
        return self.run("--session", "bench", "action", "dump-screen", "-p", "terminal_0")

    def write(self, text):
        self.run("--session", "bench", "action", "write-chars", "-p", "terminal_0", text)

    def lines(self):
        return count(self.run("--session", "bench", "action", "dump-screen", "--full"))

    def stop(self):
        self.run("kill-all-sessions", "--yes")


class Direct(Program):
    """No multiplexer at all: what the test itself costs."""

    def version(self):
        return "sh on a bare terminal"

    def attach(self):
        return ["/bin/sh"]

    def stop(self):
        pass


KINDS = {"plasmux": Plasmux, "tmux": Tmux, "screen": GnuScreen, "herdr": Herdr, "zellij": Zellij, "direct": Direct}
MULTIPLEXERS = [k for k in KINDS if k != "direct"]


class Screen:
    """The terminal a person would be sitting at, with the program attached to it."""

    # The program waits this long to start, so that the size is set before it asks.
    HEAD_START = 0.05

    def __init__(self, argv, env):
        # The last of what came, for error messages and for looking at what is on the screen.
        self.seen = collections.deque(maxlen=64)
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            time.sleep(self.HEAD_START)
            os.execvpe(argv[0], argv, env)
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, COLS, 0, 0))

    def read(self, seconds):
        """Reads once. Returns what came, or nothing."""
        if not select.select([self.fd], [], [], max(seconds, 0))[0]:
            return b""
        try:
            data = os.read(self.fd, 1 << 20)
        except OSError:
            return b""
        # Real terminals answer this one, and some programs wait for the answer.
        if b"\x1b[c" in data or b"\x1b[0c" in data:
            os.write(self.fd, b"\x1b[?62;22c")
        self.seen.append(data)
        return data

    def settle(self, quiet=0.3, limit=10):
        end = now() + limit
        while now() < end and self.read(quiet):
            pass

    def until(self, mark, limit=60):
        """Waits for `mark` and returns when it was drawn."""
        end = now() + limit
        tail = b""
        while now() < end:
            tail = tail[-len(mark):] + self.read(0.5)
            if mark in tail:
                return now()
        raise TimeoutError(f"{mark!r} never appeared; last output {b''.join(self.seen)[-300:]!r}")

    def send(self, data):
        os.write(self.fd, data)

    def close(self):
        try:
            os.kill(self.pid, signal.SIGHUP)
        except ProcessLookupError:
            pass
        os.close(self.fd)
        end = now() + 5
        while os.waitpid(self.pid, os.WNOHANG)[0] == 0:
            if now() > end:
                os.kill(self.pid, signal.SIGKILL)
            time.sleep(0.01)


# Processes

# What runs in the panes. On some systems one file, such as busybox, stands behind all of these names.
PANE_PROGRAMS = {"sh", "dash", "bash", "cat", "head", os.path.basename(PYTHON)} | {
    os.path.basename(os.path.realpath(path)) for path in ("/bin/sh", shutil.which("cat"), shutil.which("head")) if path
}


def started_from(home):
    """The process ids and program names of everything started from this private home."""
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{pid}/environ", "rb") as f:
                if f"HOME={home}".encode() in f.read().split(b"\0"):
                    yield int(pid), os.path.basename(os.readlink(f"/proc/{pid}/exe"))
        except OSError:
            pass


def processes(home):
    """The multiplexer's own processes: without the shells and what runs in them."""
    return [pid for pid, name in started_from(home) if name not in PANE_PROGRAMS]


def shells(home):
    return [pid for pid, name in started_from(home) if name in PANE_PROGRAMS]


def memory_mb(pids):
    """Proportional set size: memory shared by two processes is counted once."""
    total = 0
    for pid in pids:
        try:
            with open(f"/proc/{pid}/smaps_rollup") as f:
                total += int(re.search(r"^Pss:\s+(\d+)", f.read(), re.M)[1])
        except (ProcessLookupError, FileNotFoundError):
            pass  # A short-lived helper that has ended.
    return total / 1024


def activity(pids):
    """CPU seconds used and times woken so far, for every thread there is now."""
    found = {}
    for pid in pids:
        try:
            tasks = os.listdir(f"/proc/{pid}/task")
        except OSError:
            continue
        for task in tasks:
            try:
                with open(f"/proc/{pid}/task/{task}/schedstat") as f:
                    cpu = int(f.read().split()[0]) / 1e9
                with open(f"/proc/{pid}/task/{task}/status") as f:
                    wakes = int(re.search(r"^voluntary_ctxt_switches:\s+(\d+)", f.read(), re.M)[1])
            except (OSError, IndexError):
                continue
            found[task] = (cpu, wakes)
    return found


class Watch:
    """Adds up what threads do from now on, also those that start or end meanwhile."""

    def __init__(self, pids):
        self.pids = pids
        self.first = self.last = activity(pids)

    def look(self):
        # A thread that has ended keeps the numbers of the last look.
        self.last = {**self.last, **activity(self.pids)}

    def total(self):
        self.look()
        none = (0, 0)
        return tuple(sum(v[i] - self.first.get(k, none)[i] for k, v in self.last.items()) for i in (0, 1))


# Test data

def bulk_text(path, megabytes):
    """Made-up output of the kind agents print: coloured diffs, logs, paths and some Unicode."""
    r = random.Random(7)
    words = "error build test src main compile warning finished module client server frame token".split()
    block = []
    while sum(map(len, block)) < 1_000_000:
        kind = r.random()
        text = " ".join(r.choice(words) for _ in range(r.randint(3, 18)))
        if kind < 0.3:
            block.append(f"\x1b[32m+{r.randint(1, 900):4d} {text}\x1b[0m\r\n")
        elif kind < 0.5:
            block.append(f"\x1b[31m-{r.randint(1, 900):4d} {text}\x1b[0m\r\n")
        elif kind < 0.6:
            block.append(f"\x1b[38;2;200;{r.randint(0, 255)};90m● {text} ✓ 完了\x1b[0m\r\n")
        else:
            block.append(f"  {text}\r\n")
    one = "".join(block).encode()
    with open(path, "wb") as f:
        for _ in range(megabytes):
            f.write(one)
    return len(one) * megabytes


def recorded(name, path, times=1):
    """Unpacks one of the recordings in bench/samples."""
    with gzip.open(f"{SAMPLES}/{name}.gz") as f:
        data = f.read()
    with open(path, "wb") as f:
        for _ in range(times):
            f.write(data)


# Measurements

def typing(screen, count, marks=MARKS):
    """Milliseconds from sending a key to its echo being drawn, for `count` keys."""
    screen.send(b"exec cat\r")
    screen.settle(limit=3)
    # GNU screen resets the terminal with this when it starts. It draws nothing.
    shown = b"".join(screen.seen).replace(b"\x1b[!p", b"")
    if any(bytes([m]) in shown for m in marks):
        raise RuntimeError("the screen already shows one of the marks")
    r = random.Random(3)
    delays = []
    for n in range(count):
        key = marks[n % len(marks):][:1]
        started = now()
        screen.send(key)
        while key not in screen.read(2):
            if now() - started > 2:
                raise TimeoutError("a key was never drawn")
        delays.append((now() - started) * 1000)
        # An uneven pause, so that keys do not fall into step with a program's frames.
        end = now() + r.uniform(0.01, 0.03)
        while now() < end:
            screen.read(end - now())
        if n % len(marks) == len(marks) - 1:
            # Rubs the line out, so that a mark is never on the screen before its key is pressed.
            screen.send(b"\x15")
            end = now() + RUB_OUT
            while now() < end:
                screen.read(end - now())
    return delays


def percentile(values, p):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * p))]


class Round:
    """One round for one program. Every test starts it afresh in an empty home folder."""

    def __init__(self, kind, path, tabs, scratch):
        self.kind, self.path, self.tabs, self.scratch = kind, path, tabs, scratch
        self.bulk = scratch + "/bulk.txt"
        self.result = {}

    def __enter__(self):
        self.home = tempfile.mkdtemp(prefix=f"{self.kind}-", dir=self.scratch)
        env = {
            "HOME": self.home, "PATH": os.environ["PATH"], "SHELL": "/bin/sh", "ENV": self.home + "/.profile",
            "TERM": "xterm-256color", "COLORTERM": "truecolor", "LANG": "C.UTF-8",
            "TMPDIR": self.home, "TMUX_TMPDIR": self.home, "XDG_RUNTIME_DIR": self.home,
            "PLASMUX_SOCKET_DIR": self.home + "/run", "SSH_CONNECTION": "bench",
        }
        # Read by login shells and, through ENV, by the others.
        with open(self.home + "/.profile", "w") as f:
            f.write("PS1='ready> '\n")
        self.program = KINDS[self.kind](self.path, env)
        self.screen = None
        started = now()
        self.screen = Screen(self.program.attach(), env)
        try:
            self.started = (self.screen.until(b"ready>", 15) - started - Screen.HEAD_START) * 1000
            self.screen.settle()
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_):
        try:
            self.program.stop()
        except (RuntimeError, OSError, subprocess.SubprocessError) as why:
            print(f"{self.kind} did not stop when told to: {why}", file=sys.stderr)
        if self.screen:
            self.screen.close()
        end = now() + 5
        while processes(self.home) and now() < end:
            time.sleep(0.05)
        # All at once and more than once, because the two processes of plasmux restart each other.
        end = now() + 5
        while (left := processes(self.home)) and now() < end:
            for pid in left:
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            time.sleep(0.05)

    def client(self):
        return [self.screen.pid]

    def servers(self):
        return [p for p in processes(self.home) if p not in self.client()]

    def print_file(self, name, script):
        """Runs a script in the pane and returns the seconds until its last line is drawn."""
        # The shell shows the command as it is typed, so the mark is put together only when printed.
        with open(f"{self.home}/{name}", "w") as f:
            f.write(script + "; printf '\\nQQ%s\\n' WW\n")
        started = now()
        self.screen.send(f"sh {self.home}/{name}\r".encode())
        return self.screen.until(b"QQWW", 300) - started

    def quiet(self, pids):
        """CPU milliseconds and wakeups per second while nothing happens."""
        watch = Watch(pids)
        for _ in range(IDLE_SECONDS * 10):
            time.sleep(0.1)
            watch.look()
        cpu, wakes = watch.total()
        return cpu * 1000 / IDLE_SECONDS, wakes / IDLE_SECONDS

    # The tests

    def typing(self):
        """Typing on an otherwise quiet screen."""
        delays = typing(self.screen, KEYS)
        self.result.update(
            start_ms=self.started, type_ms=statistics.median(delays),
            type_p95_ms=percentile(delays, 0.95), type_p99_ms=percentile(delays, 0.99),
        )

    def output(self, path, name):
        """Prints a file to the screen, timed until its last line is drawn."""
        # Without echo, as a full-screen program runs. A recording asks the terminal questions, and the
        # answers would otherwise be printed into the middle of it.
        size = os.path.getsize(path) / 1e6
        everyone = processes(self.home)
        watch = Watch(everyone)
        self.result[f"{name}_mb_s"] = size / self.print_file("output.sh", f"stty -echo; cat {path}")
        if everyone:
            self.result[f"{name}_cpu_ms_mb"] = watch.total()[0] * 1000 / size

    def bulk_output(self):
        """Made-up log lines, one after the other."""
        self.output(self.bulk, "bulk")

    def agent_output(self):
        """A recorded session of a full-screen agent."""
        self.output(f"{self.scratch}/agent.txt", "agent")

    def flowing(self):
        """Makes sure that the pane next to this one really prints."""
        end, came = now() + 1, 0
        while now() < end:
            came += len(self.screen.read(end - now()))
        if came < 20_000:
            raise RuntimeError(f"{self.kind}: only {came} bytes in a second beside a busy pane")

    def busy(self):
        """Typing while the pane next to it prints without pause."""
        self.program.beside(f"while :; do cat {self.bulk}; done")
        self.flowing()
        delays = typing(self.screen, KEYS)
        self.flowing()
        self.result.update(
            busy_ms=statistics.median(delays),
            busy_p95_ms=percentile(delays, 0.95), busy_p99_ms=percentile(delays, 0.99),
        )

    def playing(self):
        """Makes sure that every agent is still at work."""
        found = sum(1 for _, name in started_from(self.home) if name == os.path.basename(PYTHON))
        if found != AGENTS:
            raise RuntimeError(f"{self.kind}: {found} of {AGENTS} agents are running")

    def agents(self):
        """Several agents at work at the pace of a real one: one beside the first pane, the others in tabs."""
        play = f"exec {PYTHON} {HERE}/player.py {self.scratch}/one-agent.txt {AGENT_PACE} "
        self.program.beside(play + "0")
        for n in range(1, AGENTS):
            self.program.behind(play + str(n))
        self.screen.settle(limit=CALM_SECONDS)
        self.playing()
        everyone = self.servers() + self.client()
        watch, started, drawn = Watch(everyone), now(), 0
        while now() - started < AGENT_SECONDS:
            drawn += len(self.screen.read(0.1))
            watch.look()
        seconds = now() - started
        cpu, wakes = watch.total()
        self.result.update(
            agents_cpu=cpu / seconds * 100, agents_wakes_s=wakes / seconds,
            agents_mb=memory_mb(everyone), agents_drawn_kb_s=drawn / seconds / 1000,
        )
        # One screen may be drawn at a slower pace, but it must be drawn.
        if not drawn:
            raise RuntimeError(f"{self.kind} drew nothing while the agents worked")
        delays = typing(self.screen, KEYS, AGENT_MARKS)
        self.result.update(
            agents_type_ms=statistics.median(delays),
            agents_type_p95_ms=percentile(delays, 0.95), agents_type_p99_ms=percentile(delays, 0.99),
        )
        self.commands()
        self.playing()

    def commands(self):
        """What another program waits for when it reads a pane or types into it."""
        reads, writes = [], []
        self.program.look()  # Herdr's pane is looked up once, outside the clock.
        self.program.write("reading")
        self.screen.settle(limit=1)
        for _ in range(COMMANDS):
            started = now()
            text = self.program.look()
            reads.append((now() - started) * 1000)
            if "reading" not in text:
                raise RuntimeError(f"{self.kind} did not give the text of the pane")
            self.screen.settle(quiet=0.01, limit=0.03)
        self.screen.send(b"\x15")
        self.screen.settle(limit=RUB_OUT)
        for _ in range(COMMANDS):
            started = now()
            self.program.write(AGENT_MARKS.decode())
            # The answer may be on the screen before the command returns; it counts when both are done.
            self.screen.until(AGENT_MARKS, 5)
            writes.append((now() - started) * 1000)
            self.screen.send(b"\x15")
            self.screen.settle(limit=RUB_OUT)
        self.result.update(read_ms=statistics.median(reads), write_ms=statistics.median(writes))

    def idle(self):
        """Memory and wakeups with one pane, then with many tabs."""
        r = self.result
        time.sleep(CALM_SECONDS)
        servers = self.servers()
        r["processes"] = len(servers) + len(self.client())
        r["server_mb"] = memory_mb(servers)
        r["client_mb"] = memory_mb(self.client())
        r["idle_cpu_ms_s"], r["idle_wakes_s"] = self.quiet(servers + self.client())
        for _ in range(self.tabs - 1):
            self.program.tab()
        self.screen.settle()
        opened = len(shells(self.home))
        if opened < self.tabs:
            raise RuntimeError(f"{self.kind} opened {opened} of {self.tabs} tabs")
        time.sleep(CALM_SECONDS)
        servers = self.servers()
        r["many_mb"] = memory_mb(servers)
        r["per_tab_mb"] = (r["many_mb"] - r["server_mb"]) / (self.tabs - 1)
        r["many_cpu_ms_s"], r["many_wakes_s"] = self.quiet(servers + self.client())

    def filled(self, script, name):
        """Memory once a script has filled the history, at once and after a quiet spell."""
        self.program.deepen()
        self.print_file("lines.sh", script)
        self.screen.settle()
        self.result[f"{name}_mb"] = memory_mb(self.servers())
        time.sleep(CALM_SECONDS)
        self.result[f"{name}_later_mb"] = memory_mb(self.servers())
        self.result[f"{name}_lines"] = self.program.lines()
        # Some count the line of the prompt and some do not.
        if self.result[f"{name}_lines"] < HISTORY - ROWS:
            raise RuntimeError(f"{self.kind} kept only {self.result[f'{name}_lines']} lines")

    def history(self):
        """Made-up log lines."""
        self.filled(f"head -n {HISTORY + ROWS} {self.bulk}", "history")

    def diff_history(self):
        """A recorded coloured diff of 10,046 lines."""
        self.filled(f"cat {self.scratch}/diff.txt", "diff")


TESTS = ["typing", "bulk_output", "agent_output", "busy", "agents", "idle", "history", "diff_history"]


ROWS_SHOWN = [
    ("agents_cpu", "Eight agents at work, CPU % of one core", 1),
    ("agents_mb", "Eight agents at work, server and client memory, MB", 1),
    ("agents_wakes_s", "Eight agents at work, wakeups per second", 0),
    ("agents_drawn_kb_s", "Eight agents at work, KB per second sent to the terminal", 0),
    ("agents_type_ms", "Key to screen beside them, median ms", 2),
    ("agents_type_p95_ms", "Key to screen beside them, 95th percentile ms", 2),
    ("agents_type_p99_ms", "Key to screen beside them, 99th percentile ms", 2),
    ("read_ms", "Command that reads a pane, ms", 1),
    ("write_ms", "Command that types into a pane, until drawn, ms", 1),
    ("size_mb", "Program file, MB", 1),
    ("start_ms", "Start to first prompt, ms", 0),
    ("type_ms", "Key to screen, median ms", 2),
    ("type_p95_ms", "Key to screen, 95th percentile ms", 2),
    ("type_p99_ms", "Key to screen, 99th percentile ms", 2),
    ("busy_ms", "Same beside a busy pane, median ms", 2),
    ("busy_p95_ms", "Same beside a busy pane, 95th percentile ms", 2),
    ("busy_p99_ms", "Same beside a busy pane, 99th percentile ms", 2),
    ("bulk_mb_s", "Large output, MB/s", 0),
    ("bulk_cpu_ms_mb", "Large output, CPU ms per MB", 1),
    ("agent_mb_s", "Recorded agent session, MB/s", 0),
    ("agent_cpu_ms_mb", "Recorded agent session, CPU ms per MB", 1),
    ("server_mb", "Server memory, one pane, MB", 1),
    ("client_mb", "Client memory, MB", 1),
    ("many_mb", "Server memory, {tabs} tabs, MB", 1),
    ("per_tab_mb", "Each extra tab, MB", 2),
    ("history_mb", "Server memory, 10,000 lines of history, MB", 1),
    ("history_later_mb", "The same after 8 quiet seconds, MB", 1),
    ("diff_mb", "Server memory, recorded diff of 10,046 lines, MB", 1),
    ("diff_later_mb", "The same after 8 quiet seconds, MB", 1),
    ("history_lines", "Made-up lines kept", 0),
    ("diff_lines", "Recorded lines kept", 0),
    ("idle_cpu_ms_s", "Idle, CPU ms per second", 2),
    ("idle_wakes_s", "Idle, wakeups per second", 1),
    ("many_wakes_s", "Idle with {tabs} tabs, wakeups per second", 1),
    ("many_cpu_ms_s", "Idle with {tabs} tabs, CPU ms per second", 2),
    ("processes", "Processes, without the shells", 0),
]


def table(report):
    names = [n for n, p in report["programs"].items() if p["median"]]
    lines = ["| | " + " | ".join(names) + " |", "| --- |" + " ---: |" * len(names)]
    for key, label, digits in ROWS_SHOWN:
        if not any(key in report["programs"][name]["median"] for name in names):
            continue
        cells = []
        for name in names:
            v = report["programs"][name]["median"].get(key)
            cells.append("" if v is None else f"{v:,.{digits}f}")
        lines.append(f"| {label.format(tabs=report['tabs'])} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def save(report, path):
    if path:
        with open(path, "w") as f:
            json.dump(report, f, indent=1)
            f.write("\n")


def within(report, limits):
    """Says how each number compares with its limit, and whether all of them hold."""
    fine = True
    print()
    for name, p in report["programs"].items():
        if name == "direct":
            continue
        for key, most in limits.items():
            # A number that was not measured must not pass as a good one.
            value = p["median"].get(key)
            ok = value is not None and value <= most
            fine = fine and ok
            shown = "not measured" if value is None else f"{value:.3g}"
            print(f"{'ok   ' if ok else 'ABOVE'} {name} {key}: {shown}, limit {most:g}")
    return fine


def cpu_name():
    with open("/proc/cpuinfo") as f:
        found = re.search(r"^model name\s*:\s*(.*)$", f.read(), re.M)
    return found[1] if found else platform.machine()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("programs", nargs="+", metavar="KIND=PATH", help=f"kinds: {', '.join(MULTIPLEXERS)}")
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--tabs", type=int, default=100)
    ap.add_argument("--only", metavar="TEST", action="append", choices=TESTS, help=f"run only these: {', '.join(TESTS)}")
    ap.add_argument("--json", metavar="FILE", help="also write every round here")
    ap.add_argument(
        "--limit", metavar="NAME=MOST", action="append", default=[],
        help="fail when a median is above this, as in server_mb=8; the names are those in the JSON",
    )
    args = ap.parse_args()
    limits = {}
    for item in args.limit:
        name, _, most = item.partition("=")
        try:
            limits[name] = float(most)
        except ValueError:
            ap.error(f"{item}: use NAME=MOST, as in server_mb=8")
        if name not in [key for key, _, _ in ROWS_SHOWN]:
            ap.error(f"{name}: no such number")
    if args.tabs < 2 or args.rounds < 1:
        ap.error("it takes at least 2 tabs and 1 round")
    if sys.platform != "linux":
        sys.exit("this needs Linux: it reads /proc to count memory and wakeups")

    chosen = {}
    for item in args.programs:
        name, _, path = item.partition("=")
        kind = name.split("@")[0]
        found = shutil.which(path or kind)
        if kind not in MULTIPLEXERS or not found:
            ap.error(f"{item}: use KIND=PATH, or KIND@LABEL=PATH to compare two builds")
        chosen[name] = (kind, os.path.abspath(found))
    chosen["direct"] = ("direct", "/bin/sh")

    # Being told to stop must still end every program that this started.
    for sign in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sign, lambda *_: sys.exit("stopped"))
    # In memory if there is room, so that no disk is measured.
    roomy = os.path.isdir("/dev/shm") and shutil.disk_usage("/dev/shm").free > 4 * BULK_MB * 1e6
    scratch = tempfile.mkdtemp(prefix="muxbench-", dir="/dev/shm" if roomy else None)
    try:
        bulk_text(scratch + "/bulk.txt", BULK_MB)
        recorded("agent", scratch + "/agent.txt", AGENT_TIMES)
        recorded("agent", scratch + "/one-agent.txt")
        recorded("diff", scratch + "/diff.txt")
        report = {
            "date": time.strftime("%Y-%m-%d"), "tabs": args.tabs, "rounds": args.rounds,
            "machine": {
                "cpu": cpu_name(), "cores": os.cpu_count(), "system": platform.platform(),
                "memory_gb": round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30),
            },
            "programs": {},
        }
        for name, (kind, path) in chosen.items():
            env = {"HOME": scratch, "PATH": os.environ["PATH"], "TERM": "xterm-256color"}
            report["programs"][name] = {"version": KINDS[kind](path, env).version(), "rounds": []}
        # One round of each in turn, so that a slow spell of the machine does not land on one program.
        for n in range(args.rounds):
            for name, (kind, path) in chosen.items():
                print(f"round {n + 1} of {args.rounds}: {name}", file=sys.stderr, flush=True)
                r = Round(kind, path, args.tabs, scratch)
                for test in args.only or TESTS:
                    if kind == "direct" and test not in ("typing", "bulk_output", "agent_output"):
                        continue
                    with r:
                        getattr(r, test)()
                if kind != "direct":
                    r.result["size_mb"] = os.path.getsize(os.path.realpath(path)) / 1e6
                report["programs"][name]["rounds"].append(r.result)
            # So that a failure in a later round does not lose this one.
            save(report, args.json)
        for p in report["programs"].values():
            p["median"] = {k: statistics.median(r[k] for r in p["rounds"]) for k in p["rounds"][0]}
            p["spread"] = {k: max(r[k] for r in p["rounds"]) - min(r[k] for r in p["rounds"]) for k in p["rounds"][0]}
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    m = report["machine"]
    print(f"{report['date']}, {m['cpu']}, {m['cores']} cores, {m['memory_gb']} GB, {m['system']}")
    for name, p in report["programs"].items():
        print(f"{name}: {p['version']}")
    print("\n" + table(report))
    save(report, args.json)
    if limits and not within(report, limits):
        sys.exit(1)


if __name__ == "__main__":
    main()
