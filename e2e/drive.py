#!/usr/bin/env python3
"""Drives a built plasmux in a real pseudo-terminal, as a person and as a script would.

usage: python3 e2e/drive.py out/plasmux

Needs only Python's standard library. Uses its own sockets and state, so it never touches a
session you have open.
"""

import base64
import fcntl
import json
import os
import pty
import re
import select
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import termios
import threading
import time

HOME = tempfile.mkdtemp(prefix="plasmux-e2e-", dir="/tmp")
# A copy of its own, so that the processes this test kills can only be the ones it started.
# Resolved, because /tmp is a link on a Mac and plasmux starts its server by the real path.
BINARY = shutil.copy(sys.argv[1], os.path.realpath(HOME) + "/plasmux")
os.chmod(HOME, 0o700)
ENV = {k: v for k, v in os.environ.items() if not k.startswith("PLASMUX")}
ENV.update(
    HOME=HOME,
    SHELL="/bin/sh",
    PS1="$ ",
    TERM="xterm-256color",
    COLORTERM="truecolor",
    PLASMUX_SOCKET_DIR=HOME + "/run",
    XDG_STATE_HOME=HOME + "/state",
    XDG_CONFIG_HOME=HOME + "/config",
    # Over SSH plasmux leaves the clipboard of the Mac it runs on alone, and so must a test.
    SSH_CONNECTION="test",
)
PREFIX = b"\x02"
failures = []


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name, flush=True)
    if not ok:
        failures.append(name)
        print("      " + repr(detail)[:1500], flush=True)


class Terminal:
    """A terminal with plasmux attached to it."""

    def __init__(self, cols=120, rows=30):
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            time.sleep(0.1)
            os.execve(BINARY, [BINARY], ENV)
        self.size(cols, rows)
        self.seen = b""

    def size(self, cols, rows):
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

    def read(self, seconds=0.3):
        end = time.time() + seconds
        while (left := end - time.time()) > 0:
            if select.select([self.fd], [], [], left)[0]:
                try:
                    data = os.read(self.fd, 65536)
                except OSError:
                    return
                if not data:
                    return
                self.seen += data

    def send(self, data, seconds=0.3):
        os.write(self.fd, data)
        self.read(seconds)

    def until(self, test, seconds=8):
        end = time.time() + seconds
        while time.time() < end:
            if test():
                return True
            self.read(0.05)
        return bool(test())


def run(*args, env=None):
    r = subprocess.run(
        [BINARY, *args], capture_output=True, text=True, env={**ENV, **(env or {})}, timeout=30
    )
    return r.returncode, r.stdout, r.stderr


def panes():
    code, out, _ = run("list", "--json")
    return json.loads(out) if code == 0 else []


def active():
    return next((p for p in panes() if p["active"]), None)


def screen(pane, lines=None):
    return run("read", str(pane), *(["--lines", str(lines)] if lines else []))[1]


# Draws on the other screen, again whenever it finds another size, and answers two keys.
FULL = r"""
import os, signal, sys, time, tty
print("before", flush=True)
time.sleep(0.6)
tty.setraw(0)
size, drawn = None, 0
def draw(*_):
    global size, drawn
    if os.get_terminal_size() != size:
        size, drawn = os.get_terminal_size(), drawn + 1
        os.write(1, b"\033[2J\033[Hdrawn%d" % drawn)
os.write(1, b"\033[?1049h")
signal.signal(signal.SIGWINCH, draw)
draw()
while key := os.read(0, 1):
    os.write(1, {b"q": b" heard", b"m": b"\033[?1049l"}.get(key, b""))
"""


def role_pids(role, session="main"):
    """The processes of this test's own binary that play `role`."""
    out = subprocess.run(["ps", "-axo", "pid=,stat=,args="], capture_output=True, text=True).stdout
    found = []
    for line in out.splitlines():
        pid, stat, args = line.split(None, 2)
        if args.startswith(f"{BINARY} -s {session} {role}") and not stat.startswith("Z"):
            found.append(int(pid))
    return found


def role_pid(role):
    """The one process that plays `role`, or None. After a crash both the holder and a window may
    start a server, and the one that came second is gone only after a second."""
    end = time.time() + 5
    while len(found := role_pids(role)) > 1 and time.time() < end:
        time.sleep(0.05)
    return found[0] if found else None


def alive(pid):
    stat = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return stat != "" and not stat.startswith("Z")


def log():
    with open(HOME + "/state/plasmux/main.log") as f:
        return f.read()


def server_pid():
    return role_pid("server")


def holder_pid():
    return role_pid("holder")


def copied(raw):
    found = re.findall(rb"\x1b\]52;c;([^\x07\x1b]*)", raw)
    return base64.b64decode(found[-1]).decode() if found else None


def main():
    t = Terminal()
    check("starts and shows one pane", t.until(lambda: len(panes()) == 1), t.seen[-500:])
    t.send(b"echo m$((40+2))k\r")
    check("a typed command runs", t.until(lambda: "m42k" in screen(1)), screen(1))

    t.send(b"echo heap[$MALLOC_MMAP_THRESHOLD_]\r")
    expected = "heap[%s]" % ENV.get("MALLOC_MMAP_THRESHOLD_", "")
    check("the server's own memory setting stays out of the shell",
          t.until(lambda: expected in screen(1)), screen(1))

    t.send(b"sleep 1; echo la$((1))ter\r", 0.2)
    t.send(PREFIX + b"d", 0.5)
    check("detaches", b"detached from main" in t.seen, t.seen[-300:])
    t = Terminal()
    check("programs run on while detached", t.until(lambda: "la1ter" in screen(1)), screen(1))

    t.send(PREFIX + b"%")
    check("splits", t.until(lambda: len(panes()) == 2), panes())
    right = active()["id"]
    t.send(PREFIX + b"\x1b[D")
    check("moves between panes", t.until(lambda: active()["id"] == 1), panes())
    width = active()["cols"]
    t.send(PREFIX + b"z")
    check("zooms", t.until(lambda: active()["cols"] > width), panes())
    t.send(PREFIX + b"z")
    t.send(PREFIX + b"\x1b[1;5C")
    check("resizes by key", t.until(lambda: active()["cols"] == width + 3), panes())
    wide = sum(p["cols"] for p in panes())
    t.send(PREFIX + b"+")
    check("widens the sidebar by key", t.until(lambda: sum(p["cols"] for p in panes()) == wide - 3), panes())
    t.send(b"\x1b[<0;32;5M\x1b[<32;24;5M\x1b[<0;24;5m")
    check("drags the sidebar", t.until(lambda: sum(p["cols"] for p in panes()) == wide + 5), panes())
    # Left at another width than usual, so that the crash below shows that it is kept.
    t.send(b"\x1b[<0;24;5M\x1b[<32;27;5M\x1b[<0;27;5m")
    t.until(lambda: sum(p["cols"] for p in panes()) == wide + 2)
    t.send(PREFIX + b"c")
    check("opens a tab", t.until(lambda: len(panes()) == 3 and active()["tab"] == 2), panes())
    t.send(PREFIX + b"1")
    check("goes back to a tab", t.until(lambda: active()["id"] == 1), panes())
    t.send(b"\x1b[<0;110;5M\x1b[<0;110;5m")
    check("a click moves the focus", t.until(lambda: active()["id"] == right), panes())
    t.send(PREFIX + b";")
    check("goes back to the last pane", t.until(lambda: active()["id"] == 1), panes())
    # A window too short for the lower half of a split leaves that pane no rows.
    server = server_pid()
    upper = run("new", "--tab", "--", "sleep", "60")[1].strip()
    run("focus", upper)
    lower = run("new", "--down", "--", "sleep", "60")[1].strip()
    t.send(b"\x1b[<0;60;20M")
    t.size(120, 3)
    t.send(b"", 0.5)
    t.send(b"\x1b[<32;60;3M\x1b[<0;60;3m")
    t.size(120, 30)
    t.send(b"", 0.5)
    check("selecting in a pane with no room is harmless", server_pid() == server, log())
    run("kill", lower)
    run("kill", upper)
    run("focus", "1")
    run("new", "--down", "--", "sleep", "60")
    t.send(PREFIX + b"\x1b[B")
    t.until(lambda: active()["id"] not in (1, right))
    t.send(PREFIX + b"!")
    check("moves a pane to its own tab", t.until(lambda: sum(p["tab"] == active()["tab"] for p in panes()) == 1), panes())
    run("kill", str(active()["id"]))
    run("focus", "1")

    os.makedirs(HOME + "/work/.git")
    with open(HOME + "/work/.git/HEAD", "w") as f:
        f.write("ref: refs/heads/fix/split-ratio\n")
    t.seen = b""
    t.send(f"cd {HOME}/work\r".encode())
    check("shows the git branch", t.until(lambda: b"split-ratio" in t.seen), t.seen[-800:])
    t.send(b"plasmux_cwd() { printf '\\033]7;file://%s\\007' \"$1\"; }; plasmux_cwd /tmp; sleep 1\r", 1.5)
    check("believes a program about its directory", active()["cwd"] == "/tmp", active())
    t.send(f"plasmux_cwd {HOME}/work\r".encode())
    run("rename", str(right), "needle")
    t.send(PREFIX + b"w")
    check("opens the list of panes", t.until(lambda: b"Go to" in t.seen), t.seen[-800:])
    t.send(b"/needle")
    t.send(b"\r")
    check("goes to the pane it found", t.until(lambda: active()["id"] == right), panes())
    # A line in the history of a pane in another tab, found from this one.
    far = run("new", "--tab", "--name", "far", "--cwd", "/usr", "--", "sh", "-c", "echo hay''stack; seq 1 300; sleep 60")[1].strip()
    run("wait", far, "--text", "300", "--timeout", "5")
    run("focus", "1")
    t.seen = b""
    t.send(PREFIX + b"f")
    check("opens the search", t.until(lambda: b"Search all panes" in t.seen), t.seen[-800:])
    t.send(b"HAYstack", 0.5)
    check("lists the line it found", b"1 line" in t.seen, t.seen[-1500:])
    t.seen = b""
    t.send(b"\r", 0.5)
    check("goes to it", active()["id"] == int(far) and b"haystack" in t.seen, (panes(), t.seen[-800:]))
    t.send(b"q")
    code, out, err = run("search", "haystack", "--json")
    found = json.loads(out)
    check("searches by command", code == 0 and [h["pane"] for h in found["hits"]] == [int(far)] and found["total"] == 1, out)
    check("says how far back a line is", "haystack" in run("read", far, "--lines", str(found["hits"][0]["lines"]))[1], out)
    here = {"PLASMUX_PANE": str(right), "PLASMUX_SESSION": "main"}
    check("from a pane it stays in its folder", json.loads(run("search", "haystack", "--json", env=here)[1])["total"] == 0)
    check("unless asked for all", json.loads(run("search", "haystack", "--all", "--json", env=here)[1])["total"] == 1)
    check("nothing found is no failure", run("search", "no such text")[:2] == (0, ""))
    # A shell that goes elsewhere counts as there.
    away = run("new", "--tab", "--cwd", "/usr", "--", "sh", "-c", "cd /; echo wan''derer; exec sleep 60")[1].strip()
    run("wait", away, "--text", "wanderer", "--timeout", "5")
    inside = {"PLASMUX_PANE": far, "PLASMUX_SESSION": "main"}
    check("a pane that left the folder is left out", json.loads(run("search", "wanderer", "--json", env=inside)[1])["total"] == 0)
    run("kill", away)
    run("kill", far)
    run("focus", "1")
    t.seen = b""
    code = run("theme", "icefish")[0]
    t.until(lambda: b"48;2;242;247;249" in t.seen)
    check("changes the theme of a running session", code == 0 and b"48;2;242;247;249" in t.seen, t.seen[-300:])
    check("remembers the theme", "* icefish" in run("theme")[1], run("theme"))
    check("refuses an unknown theme", run("theme", "nope")[0] == 2)
    t.seen = b""
    t.send(b"printf '\\033]11;?\\007'; read -r x\r", 0.5)
    t.send(b"\r")
    check("tells programs the ground colour", "f2f2/f7f7/f9f9" in screen(1), screen(1))
    run("theme", "plasma")

    code, out, err = run("new", "--down", "--name", "job", "--", "sh", "-c", "echo RE''ADY; sleep 1; exit 7")
    job = out.strip()
    check("new prints the pane", code == 0 and job.isdigit(), (code, out, err))
    check("new leaves the focus alone", active()["id"] == 1, panes())
    check("waits for text", run("wait", job, "--text", "READY", "--timeout", "10")[0] == 0)
    check("waits for the exit code", run("wait", job, "--exit", "--timeout", "10")[0] == 7)
    left = run("new", "--tab", "--", "sh", "-c", "sleep 3 & sleep 1; exit 5")[1].strip()
    check("sees an exit while a child holds the terminal", run("wait", left, "--exit", "--timeout", "2")[0] == 5)
    trap = run("new", "--tab", "--", "sh", "-c", f"trap 'echo bye >{HOME}/bye; exit 9' HUP; echo UP; while :; do sleep 0.1; done")[1].strip()
    run("wait", trap, "--text", "UP", "--timeout", "5")
    run("kill", trap)
    check("a closed program may tidy up", run("wait", trap, "--exit", "--timeout", "3")[0] == 9 and os.path.exists(HOME + "/bye"))
    check("a wait times out", run("wait", "1", "--state", "done", "--timeout", "1")[0] == 124)
    run("send", "1", "echo se$((1+1))nt", "--enter")
    check("sends and reads", t.until(lambda: "se2nt" in screen(1)), screen(1))

    inside = {"PLASMUX_PANE": str(right), "PLASMUX_SESSION": "main"}
    run("status", "blocked", "-m", "need a key", env=inside)
    state = next(p for p in panes() if p["id"] == right)
    check("a pane reports its state", state["state"] == "blocked" and state["message"] == "need a key", state)
    watch = subprocess.Popen([BINARY, "watch"], env=ENV, stdout=subprocess.PIPE, text=True)
    first = json.loads(watch.stdout.readline())
    told = next(p for p in first["panes"] if p["id"] == right)
    check("a watcher hears how it is", first["open"] and told["agent"] and told["state"] == "blocked", first)
    run("status", "blocked", "-m", "still need a key", env=inside)
    told = next(p for p in json.loads(watch.stdout.readline())["panes"] if p["id"] == right)
    check("and hears of a change", told["message"] == "still need a key" and told["state_ms"] < 60_000, told)
    watch.kill()
    watch.communicate()
    was = active()["id"]
    tabs = {p["tab"] for p in panes()}
    t.seen = b""
    t.send(PREFIX + b"W")
    check("opens the world", t.until(lambda: "▀".encode() in t.seen and b"enter go" in t.seen), t.seen[-300:])
    check("in a tab of its own", active()["tab"] not in tabs and active()["title"] == "world", panes())
    t.read(0.5)
    t.seen = b""
    t.read(1.5)
    check("the world moves, and sends little", 0 < len(t.seen) < 40_000, len(t.seen))
    t.send(b"q", 1)
    check("q goes back to where it was opened", active()["id"] == was, panes())
    t.seen = b""
    t.read(1.5)
    check("a closed world is still", t.seen == b"", t.seen[:300])
    t.send(PREFIX + b"W", 1)
    t.send(PREFIX + b"W")
    check("the same key closes it", t.until(lambda: {p["tab"] for p in panes()} == tabs), panes())
    t.send(PREFIX + b"W", 1)
    t.send(b"\r")
    check("goes from a hero to its pane", t.until(lambda: active()["id"] == right), panes())
    check("and the world closes", t.until(lambda: {p["tab"] for p in panes()} == tabs), panes())
    # The example that the guide points to.
    example = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../examples/views/party")
    shutil.copytree(example, HOME + "/config/plasmux/views/party")
    t.seen = b""
    code, out, err = run("view", "party")
    seen = t.until(lambda: b"THE PARTY" in t.seen and b"still need a key" in t.seen)
    check("opens a view that someone added", code == 0 and seen, (out, err, t.seen[-300:]))
    listed = json.loads(run("view", "--json")[1])
    check("lists the views", [(v["name"], v["current"]) for v in listed] == [("world", False), ("party", True)], listed)
    check("does not know others", run("view", "nope")[0] == 1)
    t.until(lambda: "views/party" not in open(HOME + "/state/plasmux/main.json").read(), 2)
    saved = json.load(open(HOME + "/state/plasmux/main.json"))
    check("a view is not saved", all("views/party" not in p["cwd"] for p in saved["panes"]) and len(saved["tabs"]) == len(tabs), saved)
    # One that cannot start changes nothing.
    os.mkdir(HOME + "/config/plasmux/views/bad")
    open(HOME + "/config/plasmux/views/bad/run", "w").write("not a program")
    code, _, err = run("view", "bad")
    check("says when a view cannot start", code == 1 and "could not start" in err, (code, err))
    check("and keeps the one there was", any("views/party" in p["cwd"] for p in panes()) and run("view")[1].count("* party") == 1, panes())
    t.send(PREFIX + b"W")
    check("the key closes that one too", t.until(lambda: {p["tab"] for p in panes()} == tabs), panes())
    t.send(PREFIX + b"W", 1)
    numbers = [p["id"] for p in panes() if p["agent"]]
    t.send(str(numbers.index(right) + 1).encode())
    check("a view can go to an agent", t.until(lambda: active()["id"] == right), (numbers, panes()))
    run("focus", "1")
    t.send(PREFIX + b"a")
    check("jumps to the blocked agent", t.until(lambda: active()["id"] == right), panes())
    run("send", str(right), "printf '\\033]7501;state=working:msg=aGk\\007'", "--enter")
    check("hears OSC 7501", run("wait", str(right), "--state", "working", "--timeout", "5")[0] == 0, panes())
    check("and its message", any(p["message"] == "hi" for p in panes()), panes())
    run("send", str(right), "printf '\\033]7501;state=done:id=part\\007\\033]7501;state=idle\\007'", "--enter")
    # Typing the line did not clear "working", so rest means that the work ended.
    check("work that ends in rest is done", run("wait", str(right), "--state", "done", "--timeout", "5")[0] == 0, panes())
    os.makedirs(HOME + "/.claude")
    os.makedirs(HOME + "/dotfiles")
    mine = '{\n\t"model": "opus",\n\t"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "say hi"}]}]}\n}\n'
    with open(HOME + "/dotfiles/settings.json", "w") as f:
        f.write(mine)
    os.chmod(HOME + "/dotfiles/settings.json", 0o640)
    link = HOME + "/.claude/settings.json"
    os.symlink("../dotfiles/settings.json", link)
    answer = lambda *words: (lambda r: (r[0], json.loads(r[1])))(run(*words, "--json"))
    check("answers in JSON", answer("read", "1")[1]["pane"] == 1 and answer("focus", str(right)) == (0, {"ok": True, "pane": right}))
    check("fails in JSON", answer("read", "999") == (1, {"ok": False, "error": "there is no pane 999"}), answer("read", "999"))
    check("a wrong command fails in JSON", answer("nonsense")[0] == 2)
    check("a wait times out in JSON", answer("wait", "1", "--state", "done", "--timeout", "1") == (124, {"ok": False, "error": "timed out"}))
    code, out, err = run("hooks", "install", "claude")
    added = json.load(open(link))
    check("adds hooks", code == 0 and "Stop" in added["hooks"] and "Notification" in added["hooks"], (out, err, added))
    check("keeps a linked file and its mode", os.path.islink(link) and os.stat(link).st_mode & 0o777 == 0o640)
    command = added["hooks"]["Notification"][0]["hooks"][0]["command"]
    # From a program that goes on for a moment, as an agent does, or the state would clear at once.
    with open(HOME + "/hook.sh", "w") as f:
        f.write(command + "\nsleep 1\n")
    run("send", str(right), f"sh {HOME}/hook.sh", "--enter")
    check("a hook reports from a pane", run("wait", str(right), "--state", "blocked", "--timeout", "5")[0] == 0, panes())
    run("send", str(right), "sh -c 'printf \"\\033]7501;state=working\\007\"; sleep 1'", "--enter")
    check("a program reports", run("wait", str(right), "--state", "working", "--timeout", "5")[0] == 0, panes())
    check("its state clears when it exits", run("wait", str(right), "--state", "clear", "--timeout", "5")[0] == 0, panes())
    run("focus", "1")
    run("send", str(right), "sh -c 'printf \"\\033]7501;state=done\\007\"; sleep 0.5'", "--enter")
    run("wait", str(right), "--state", "done", "--timeout", "5")
    t.read(1)
    check("a result nobody has seen outlives it", [p["state"] for p in panes() if p["id"] == right] == ["done"], panes())
    run("focus", str(right))
    check("and clears once seen", t.until(lambda: active()["state"] == "unknown"), panes())
    quiet = subprocess.run(command, shell=True, env=ENV, capture_output=True)
    check("a hook outside plasmux does nothing", (quiet.returncode, quiet.stdout, quiet.stderr) == (0, b"", b""), quiet)
    run("hooks", "remove", "claude")
    check("removing hooks leaves the rest", json.load(open(link)) == json.loads(mine), open(link).read())
    plugin = HOME + "/config/opencode/plugins/plasmux.js"
    run("hooks", "install", "opencode")
    check("adds the OpenCode plugin", os.path.exists(plugin))
    run("hooks", "remove", "opencode")
    check("removes it", not os.path.exists(plugin))
    with open(plugin, "w") as f:
        f.write("mine")
    check("leaves another plugin alone", run("hooks", "install", "opencode")[0] == 1 and open(plugin).read() == "mine")
    # Keys from a file.
    with open(HOME + "/config/plasmux/keys", "w") as f:
        f.write("prefix ctrl-a\nv split-right\nq dance\n")
    code, out, err = run("keys", "load")
    check("says which key line is wrong", code == 1 and "line 3" in err and "dance" in err, (code, out, err))
    count = len(panes())
    t.send(b"\x01v")
    check("a changed prefix and key work", t.until(lambda: len(panes()) == count + 1), panes())
    t.send(b"\x01?")
    check("help shows the changed keys", b"ctrl-a, then" in t.seen and b"v" in t.seen, t.seen[-800:])
    t.send(b"q")
    run("kill", str(active()["id"]))
    os.remove(HOME + "/config/plasmux/keys")
    # Sounds. Over SSH, as here, they are the terminal's bell.
    def rings(state, first=b""):
        time.sleep(1.1)
        t.send(first)
        run("status", "working", env=inside)
        t.send(b"", 0.2)
        t.seen = b""
        run("status", state, env=inside)
        t.send(b"", 0.5)
        return b"\x07" in re.sub(rb"\x1b\][^\x07\x1b]*(\x07|\x1b\\)", b"", t.seen)

    run("focus", "1")
    check("rings when an agent is done", rings("done"))
    check("rings when an agent needs someone", rings("blocked"))
    check("stays quiet about a pane that starts to work", not rings("working"))
    run("focus", str(right))
    check("stays quiet about the pane in front", not rings("blocked", b"\x1b[I"))
    check("rings when the window is not in front", rings("blocked", b"\x1b[O"))
    check("turns the sound off", run("sound", "off")[0] == 0 and run("sound")[1] == "off\n" and not rings("blocked"))
    check("refuses an unknown sound", run("sound", "loud")[0] == 2)
    run("sound", "on")
    t.send(b"\x1b[I")
    run("status", "clear", env=inside)
    check("without the file the usual keys are back", run("keys", "load")[0] == 0 and "prefix ctrl-b\n" in run("keys")[1])
    t.until(lambda: len(panes()) == count)
    check("status outside a session is quiet", run("status", "working") == (0, "", ""))

    run("focus", "1")
    # Agents take the one as a new line and the other as send.
    t.send(b"stty raw -echo; echo rea$((1))dy; head -c 2 | od -An -tx1; stty sane\r")
    t.until(lambda: "rea1dy" in screen(1))
    t.send(b"\n")
    t.send(b"\r")
    check("tells ctrl-j from enter", t.until(lambda: "0a 0d" in " ".join(screen(1).split())), screen(1))
    t.send(b"seq 1 30000; echo en$((1))d\r")
    check("keeps up with output", t.until(lambda: "en1d" in screen(1)), screen(1))
    check("keeps history", "29500" in screen(1, 1000))
    t.seen = b""
    t.send(PREFIX + b"[")
    t.send(b"?^29\x7f")
    t.send(b"\r")
    t.send(b"Vy")
    check("copy mode copies a line", t.until(lambda: copied(t.seen) is not None), t.seen[-300:])
    t.send(b"cat\r")
    t.send(b"\x1b[200~pasted\ntext\x1b[201~\r\x04")
    check("pastes", t.until(lambda: screen(1).count("pasted") >= 2), screen(1))

    t.size(90, 24)
    os.kill(t.pid, signal.SIGWINCH)
    check("follows the terminal's size", t.until(lambda: sum(p["cols"] for p in panes() if p["tab"] == 1) == 89), panes())

    # Resolved, because /tmp is a link on a Mac and a program may report it by either name.
    places = lambda: [(p["tab"], os.path.realpath(p["cwd"])) for p in panes()]
    before = places()
    alive_now = lambda: [(p["id"], p["pid"]) for p in panes()]
    ids = alive_now()
    # The highest number there has been belongs to a pane that is gone.
    used = int(run("new", "--tab", "--", "sleep", "60")[1])
    job = run("new", "--tab", "--", "sh", "-mc", "sleep 1234 & echo $! >" + HOME + "/job; exec sleep 60")[1].strip()
    run("send", "1", "kept=safe", "--enter")
    full = run("new", "--tab", "--", sys.executable, "-c", FULL)[1].strip()
    run("wait", full, "--text", "drawn1", "--timeout", "5")
    agent = run("new", "--tab", "--", "sh")[1].strip()
    run("send", agent, "sh -c 'printf \"\\033]7501;state=working\\007\"; read x'", "--enter")
    check("an agent works in a shell", run("wait", agent, "--state", "working", "--timeout", "5")[0] == 0, panes())
    last = int(run("new", "--tab", "--", "sleep", "60")[1])
    run("kill", str(last))
    run("status", "blocked", "-m", "need a key", env=inside)
    run("focus", full)
    time.sleep(1)
    run("rename", str(right), "renamed")
    time.sleep(0.5)
    before_all = places()
    room = active()["cols"]
    t.seen = b""
    os.kill(server_pid(), signal.SIGKILL)
    check("programs outlive the server", t.until(lambda: set(ids) <= set(alive_now())), (ids, panes()))
    check("the layout is as it was", places() == before_all and active()["id"] == int(full), (before_all, panes()))
    state = next(p for p in panes() if p["id"] == right)
    check("and so is the sidebar", t.until(lambda: active()["cols"] == room), (room, active()))
    check("agents keep their state", (state["state"], state["message"]) == ("blocked", "need a key"), state)
    check("and panes their names", state["title"] == "renamed", state)
    check("an agent goes on working", next(p for p in panes() if p["id"] == int(agent))["state"] == "working", panes())
    run("send", agent, "", "--enter")
    check("and its state still clears when it exits", run("wait", agent, "--state", "clear", "--timeout", "5")[0] == 0, panes())
    check("the screen comes back", "en1d" in screen(1, 200) or "pasted" in screen(1), screen(1, 200))
    check("the window comes back by itself", t.until(lambda: b"\x1b[2J" in t.seen and len(t.seen) > 500), t.seen[-300:])
    run("send", "1", "echo $kept$((40+2))", "--enter")
    check("a shell keeps its variables", t.until(lambda: "safe42" in screen(1)), screen(1))
    check("a full-screen program draws itself again", t.until(lambda: "drawn3" in screen(int(full))), screen(int(full)))
    run("send", full, "q")
    check("and hears its keys", t.until(lambda: "heard" in screen(int(full))), screen(int(full)))
    run("send", full, "m")
    check("the screen under it comes back too", t.until(lambda: "before" in screen(int(full))), screen(int(full)))
    new = int(run("new", "--tab", "--", "sleep", "60")[1])
    check("a pane number is not used twice", new > last, (new, last))
    with open(HOME + "/job") as f:
        child = int(f.read())
    run("focus", "1")
    for pane in (full, job, agent, str(new), str(used)):
        run("kill", pane)
    check("a program that came back can be closed", run("wait", full, "--exit", "--timeout", "5")[0] == 255 and len(panes()) == len(before), panes())
    check("with the jobs it started", t.until(lambda: not alive(child)), child)

    os.kill(holder_pid(), signal.SIGKILL)
    check("the server replaces a lost holder", t.until(lambda: holder_pid() is not None), "")
    time.sleep(0.8)
    os.kill(server_pid(), signal.SIGKILL)
    check("and programs are safe with the new one", t.until(lambda: alive_now() == ids), (ids, panes()))
    # Nobody is attached or asking, so only the holder can have started the next server.
    time.sleep(1.5)
    t.send(PREFIX + b"d")
    t.until(lambda: b"detached from" in t.seen)
    os.kill(server_pid(), signal.SIGKILL)
    time.sleep(1.5)
    check("a server comes back without being asked", server_pid() is not None, log())
    os.kill(server_pid(), signal.SIGKILL)
    time.sleep(1.5)
    check("a server that keeps failing is left alone", server_pid() is None, log())
    run("status", "done", env=inside)
    check("an agent can still say what it did", next(p for p in panes() if p["id"] == right)["state"] == "done", panes())
    t = Terminal(90, 24)
    check("until a person comes back", t.until(lambda: alive_now() == ids), (ids, panes()))

    t.until(lambda: b"for keys" in t.seen)
    # The server is held still, or it would replace the holder.
    server = server_pid()
    os.kill(server, signal.SIGSTOP)
    os.kill(holder_pid(), signal.SIGKILL)
    t.until(lambda: holder_pid() is None)
    os.kill(server, signal.SIGKILL)
    check("says when all of it dies", t.until(lambda: b"unexpectedly" in t.seen), t.seen[-300:])
    run("new", "--right", "--", "sleep", "60")
    check("a command brings the layout back too", len(panes()) == len(before) + 1, panes())
    run("kill", str(max(p["id"] for p in panes())))
    t = Terminal(90, 24)
    check("brings the layout back", t.until(lambda: places() == before), (before, panes()))

    for junk in (b"\xff" * 64, b"\x02\0\0\0\x02x", b"\0\0\0\0", b"\x03\0\0\0\x07{}", b"\x05\0\0\0\x01\x63\0\0\0", b"\x10\0\0\0\x01"):
        c = socket.socket(socket.AF_UNIX)
        c.connect(HOME + "/run/main.sock")
        c.sendall(junk)
        c.settimeout(0.2)
        try:
            c.recv(4096)
        except OSError:
            pass
        c.close()
    check("bad messages do not stop the server", len(panes()) == len(before), panes())

    # Only a shell at its prompt has nothing to lose. A job behind one counts as much as one in front.
    command = int(re.search(r"K_COMMAND: u8 = (\d+)", open(os.path.dirname(os.path.abspath(__file__)) + "/../wire/frames.blood").read())[1])

    def running():
        with socket.socket(socket.AF_UNIX) as c:
            c.settimeout(5)
            c.connect(HOME + "/run/main.sock")
            body = json.dumps({"cmd": "running"}).encode()
            c.sendall(struct.pack("<IB", len(body) + 1, command) + body)
            got = b""
            while data := c.recv(65536):
                got += data
        return sorted(p["id"] for p in json.loads(got[5:])["panes"])

    def stop(typed, *words):
        """Runs stop in a terminal of its own. Returns its exit code and what it said."""
        pid, fd = pty.fork()
        if pid == 0:
            os.execve(BINARY, [BINARY, "stop", *words], ENV)
        said, sent = b"", False
        while True:
            try:
                data = os.read(fd, 4096)
            except OSError:
                break
            if not data:
                break
            said += data
            if b"[y/N]" in said and not sent:
                os.write(fd, typed)
                sent = True
        os.close(fd)
        return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), said

    quiet = int(run("new", "--name", "quiet")[1])
    behind = int(run("new", "--name", "behind")[1])
    front = int(run("new", "--name", "ahead", "--", "sleep", "300")[1])
    became = int(run("new", "--name", "became")[1])
    run("send", str(became), "exec sleep 302", "--enter")
    script = int(run("new", "--name", "script", "--", "/bin/sh", "-c", "read never")[1])
    run("send", str(behind), "sleep 301 &", "--enter")
    check("a job behind a shell still runs", t.until(lambda: {behind, front} <= set(running())), running())
    check("so does what a shell became", t.until(lambda: became in running()), running())
    check("and a script that starts nothing", script in running(), running())
    check("a shell at its prompt does not", quiet not in running(), running())
    for typed in (b"\n", b"n\n", b"\x04"):
        code, said = stop(typed)
        check(f"stop can be refused with {typed}", code == 1 and b"behind" in said and b"ahead" in said and b"quiet" not in said and b"folders" in said and run("list")[0] == 0, (code, said))

    code, said = stop(b"y\n")
    check("stop goes ahead after a yes", code == 0 and b"[y/N]" in said, (code, said))
    check("stop ends the session", t.until(lambda: b"session main ended" in t.seen), t.seen[-300:])
    check("nothing is left running", run("list")[0] == 1 and t.until(lambda: role_pid("holder") is None and role_pid("server") is None))

    # The system may still take a connection for a server that has just been killed. A window has
    # to hear an answer before it settles on one.
    path, attach = HOME + "/run/main.sock", re.compile(rb"^....\x01", re.S)
    if os.path.exists(path):
        os.remove(path)
    asked = []

    def answer_nothing(dying):
        try:
            while len(asked) < 5:
                c = dying.accept()[0]
                c.settimeout(1)
                asked.append(c.recv(4096))
                c.close()
        except OSError:
            pass

    with socket.socket(socket.AF_UNIX) as dying:
        dying.bind(path)
        dying.listen(4)
        dying.settimeout(1)
        # Beside the reading, because a Mac drops what a window wrote if nobody reads it in time.
        beside = threading.Thread(target=answer_nothing, args=(dying,))
        beside.start()
        t = Terminal(90, 24)
        told = t.until(lambda: b"unexpectedly" in t.seen)
        beside.join()
    check("a dying server is not taken for a live one", asked and attach.match(asked[0]) and not any(attach.match(a) for a in asked[1:]), asked)
    check("and the window says so", told, t.seen[-300:])


# Stands in for an agent. It takes one message at a time, writes down what it got, and runs what
# comes after "run:". "ask" makes it wait for a key first.
AGENT = r"""
import os, subprocess, sys, time, tty
say = lambda state: os.write(1, b"\033]7501;state=" + state + b"\007")
log, slow = open(sys.argv[1], "a", buffering=1), float(sys.argv[2])
tty.setraw(0)
os.write(1, b"\033[?2004h")
say(b"idle")
got, pasting = b"", False
while data := os.read(0, 1):
    got += data
    if got.endswith(b"\033[200~"): pasting = True
    if got.endswith(b"\033[201~"): pasting = False
    if data == b"\x04" and not pasting: break
    if data != b"\r" or pasting: continue
    text, got = got.decode().replace("\033[200~", "").replace("\033[201~", "").strip(), b""
    log.write(repr(text) + "\n")
    say(b"working")
    time.sleep(slow)
    if "ask" in text:
        say(b"blocked")
        log.write("key " + repr(os.read(0, 1)) + "\n")
        say(b"working")
        time.sleep(0.3)
    if "run:" in text:
        subprocess.run(text.split("run:", 1)[1], shell=True, start_new_session=True)
    say(b"done")
"""


def messages():
    """Agents that write to each other, in a session of their own."""
    mail = lambda *args, **more: run("-s", "mail", *args, **more)
    for name in ("one", "one/below", "two"):
        os.makedirs(f"{HOME}/{name}")
    with open(HOME + "/agent.py", "w") as f:
        f.write(AGENT)

    def agent(name, folder, slow="0.2"):
        pane = mail("new", "--name", name, "--cwd", f"{HOME}/{folder}", "--", sys.executable, HOME + "/agent.py", f"{HOME}/{name}.log", slow)[1].strip()
        mail("wait", pane, "--state", "idle,done", "--timeout", "5")
        return pane

    def got(name):
        with open(f"{HOME}/{name}.log") as f:
            return f.read().splitlines()

    def until(test, seconds=8):
        end = time.time() + seconds
        while time.time() < end and not test():
            time.sleep(0.05)
        return test()

    listed = lambda pane: next(p for p in json.loads(mail("list", "--json")[1]) if p["id"] == int(pane))
    shell = mail("new", "--name", "shell", "--cwd", HOME + "/one")[1].strip()
    a, b, far = agent("a", "one"), agent("b", "one/below", "1"), agent("far", "two")

    time.sleep(0.5)
    code, out, err = mail("tell", shell, "echo hello")
    check("a shell takes no messages", code == 1 and "no agent" in err, (code, out, err))
    check("an agent at rest gets one at once", mail("tell", b, "first\nline") [:2] == (0, "delivered\n") and until(lambda: len(got("b")) == 1), got("b"))
    check("with a word on where it came from", "outside the panes" in got("b")[0] and got("b")[0].endswith("first\\nline'"), got("b"))
    check("one at work gets it later", mail("tell", b, "second")[1] == "waiting\n" and json.loads(mail("tell", b, "third", "--json")[1]) == {"ok": True, "pane": int(b), "delivered": False})
    check("and shows that they wait", listed(b)["mail"] == 2 and len(got("b")) == 1, listed(b))
    # The first rest is not the end: two messages are still to come.
    check("a wait is for all of it", mail("wait", b, "--timeout", "9")[1] == "done\n" and len(got("b")) == 2 and "second" in got("b")[1] and "third" in got("b")[1], got("b"))

    # `a` asks `b`, which answers. Neither says who it is, and one of them claims to be another.
    tell = f"PLASMUX_PANE={far} {BINARY} tell"
    mail("send", a, f"run: {tell} {b} 'run: {tell} {a} pong'", "--enter")
    check("an answer comes back", until(lambda: got("a")[-1:] and got("a")[-1].endswith("\\npong'")), (got("a"), got("b")))
    check("signed with the real pane", f"agent in pane {a} (a), not from the person" in got("b")[-1] and f"agent in pane {b} (b)" in got("a")[-1], (got("a"), got("b")))
    mail("wait", a, "--state", "done", "--timeout", "5")
    mail("send", a, f"run: {tell} {far} hello 2>{HOME}/refused; {tell} {far} --all really", "--enter")
    check("another folder needs --all", until(lambda: len(got("far")) == 1) and "really" in got("far")[0] and "another folder" in open(HOME + "/refused").read(), got("far"))

    # What waits for a person is not answered by a message.
    mail("wait", a, "--state", "done", "--timeout", "5")
    mail("send", a, "ask", "--enter")
    mail("wait", a, "--state", "blocked", "--timeout", "5")
    said = mail("tell", a, "yes")[1]
    time.sleep(0.5)
    check("a message does not answer a question", said == "waiting\n" and got("a")[-1] == "'ask'", got("a"))
    mail("send", a, "n")
    check("it comes after the person's answer", until(lambda: got("a")[-1].endswith("\\nyes'")) and got("a")[-2] == "key b'n'", got("a"))

    # Nor does one end up in what is being written.
    mail("wait", a, "--state", "done", "--timeout", "5")
    mail("send", a, "half a ")
    mail("send", b, "status", "--enter")
    said = mail("tell", a, "wait for me")[1]
    # A crash loses no message, and does not forget the half line either.
    time.sleep(1)
    os.kill(role_pids("server", "mail")[0], signal.SIGKILL)
    until(lambda: mail("list")[0] == 0)
    check("a message waits for a half-written line, through a crash", said == "waiting\n" and listed(a)["mail"] == 1 and "wait for me" not in got("a")[-1], (listed(a), got("a")))
    mail("send", a, "line, ask", "--enter")
    mail("wait", a, "--state", "blocked", "--timeout", "5")
    mail("send", a, "y")
    check("and comes after it", until(lambda: "wait for me" in got("a")[-1]) and got("a")[-3] == "'half a line, ask'", got("a"))

    # The agent ends with a message to come. The shell that is left must not run it.
    inner = mail("new", "--name", "inner", "--cwd", HOME + "/one", "--", "sh")[1].strip()
    mail("send", inner, f"{sys.executable} {HOME}/agent.py {HOME}/inner.log 1", "--enter")
    mail("wait", inner, "--state", "idle", "--timeout", "5")
    mail("tell", inner, "work")
    mail("wait", inner, "--state", "working", "--timeout", "5")
    said = mail("tell", inner, f"$(touch {HOME}/ran)")[1]
    os.kill(int(subprocess.run(["pgrep", "-f", HOME + "/inner.log"], capture_output=True, text=True).stdout.split()[0]), signal.SIGKILL)
    check("a shell does not get what was meant for an agent", said == "waiting\n" and until(lambda: listed(inner)["mail"] == 0) and not os.path.exists(HOME + "/ran") and "Message" not in mail("read", inner)[1], (listed(inner), mail("read", inner)))

    # One that ends as soon as it is done leaves its message to nobody, and holds up no wait.
    brief = "printf '\\033[?2004h\\033]7501;state=working\\007'; sleep 1; printf '\\033]7501;state=done\\007'"
    with open(HOME + "/brief.py", "w") as f:
        f.write(f"import subprocess\nsubprocess.run({brief!r}, shell=True)\n")
    inner = mail("new", "--name", "brief", "--cwd", HOME + "/one", "--", "sh")[1].strip()
    mail("send", inner, f"{sys.executable} {HOME}/brief.py", "--enter")
    mail("wait", inner, "--state", "working", "--timeout", "5")
    said = mail("tell", inner, f"$(touch {HOME}/ran)")[1]
    ended = mail("wait", inner, "--timeout", "5")
    time.sleep(0.6)
    check("nor when the agent ends as it is done", said == "waiting\n" and ended[1] == "done\n" and not os.path.exists(HOME + "/ran") and "Message" not in mail("read", inner)[1], (said, ended, mail("read", inner)))
    # A name alone does not show that a program ever says when it is at rest.
    os.symlink(shutil.which("sleep"), HOME + "/aider")
    silent = mail("new", "--cwd", HOME + "/one", "--", HOME + "/aider", "60")[1].strip()
    check("a silent agent takes no messages", mail("tell", silent, "hello")[0] == 1, mail("list"))
    mail("stop")


# Stands in for a busy disk: putting the layout file in place takes a second.
SLOW = r"""
#define _GNU_SOURCE
#include <dlfcn.h>
#include <string.h>
#include <unistd.h>
int renameat(int from_dir, const char *from, int to_dir, const char *to) {
    size_t n = strlen(to);
    if (n >= 10 && strcmp(to + n - 10, "/slow.json") == 0) sleep(1);
    int (*real)(int, const char *, int, const char *) = dlsym(RTLD_NEXT, "renameat");
    return real(from_dir, from, to_dir, to);
}
"""


# Shows a red picture behind its text, and says how large its terminal is in pixels.
PICTURE = r"""
import base64, fcntl, struct, sys, termios, time
data = base64.b64encode(b"\xff\0\0" * 30 * 40).decode()
def size(): return struct.unpack("HHHH", fcntl.ioctl(0, termios.TIOCGWINSZ, b" " * 8))[2:]
end = time.time() + 5
while not size()[0] and time.time() < end: time.sleep(0.05)
print("\x1b[H\x1b[2J\n\n\x1b_Ga=T,f=24,s=30,v=40,i=9,q=2,C=1,z=-1500000000;%s\x1b\\over" % data, flush=True)
print("pixels %d %d" % size(), flush=True)
time.sleep(600)
"""


def pictures():
    """Programs show pictures in their panes, where the terminal can show them."""
    open(HOME + "/picture.py", "w").write(PICTURE)
    placed = re.compile(rb"\x1b\[(\d+);(\d+)H\x1b_Ga=p,[^;\x1b]*w=30,h=40")
    plain = Terminal(100, 30)
    plain.read(1)
    t = Terminal(100, 30)
    fcntl.ioctl(t.fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 100, 1000, 600))
    check("the terminal is asked if it shows pictures", t.until(lambda: b"\x1b_Gi=31337," in t.seen))
    t.send(b"\x1b_Gi=31337;OK\x1b\\")
    code, pane, _ = run("new", "--right", "--", sys.executable, HOME + "/picture.py")
    pane = pane.strip()
    check("a picture reaches the terminal", t.until(lambda: placed.search(t.seen)), t.seen[-400:])
    row, col = map(int, (placed.search(t.seen) or [0, 0, 0]).groups()) if placed.search(t.seen) else (0, 0)
    check("at its place in the pane", row == 4 and col > 40, (row, col))
    check("and its data once", t.seen.count(b"_Ga=t,f=24,s=30,v=40") == 1)
    check("the program knows its size in pixels", t.until(lambda: re.search(r"pixels [1-9]\d+0 [1-9]\d+0", screen(pane))), screen(pane))
    t.seen = b""
    t.size(100, 28)
    fcntl.ioctl(t.fd, termios.TIOCSWINSZ, struct.pack("HHHH", 28, 100, 1000, 560))
    check("a resized terminal is told again where it is", t.until(lambda: placed.search(t.seen), 3), t.seen[-300:])
    t.read(0.3)
    t.seen = b""
    t.send(b"\x02c", 0.6)
    check("it goes when its tab does", b"_Ga=d,d=i," in t.seen, t.seen[-300:])
    t.seen = b""
    t.send(b"\x02p", 0.6)
    check("and comes back without its data", placed.search(t.seen) and b"_Ga=t" not in t.seen, t.seen[-300:])
    pixels = ("import fcntl, struct, termios, time\nwhile True:\n    print('pixels %d.' % struct.unpack('HHHH', "
              "fcntl.ioctl(0, termios.TIOCGWINSZ, b' ' * 8))[2], flush=True)\n    time.sleep(0.1)")
    asker = run("new", "--tab", "--", sys.executable, "-c", pixels)[1].strip()
    run("focus", asker)
    last = lambda: (re.findall(r"pixels (\d+)\.", screen(asker)) or ["none"])[-1]
    with_pictures = t.until(lambda: last() not in ("0", "none"))
    other = Terminal(100, 28)
    check("programs hear when the terminal in use shows none", with_pictures and other.until(lambda: last() == "0"), last())
    other.send(b"\x02d", 0.3)
    os.close(other.fd)
    run("kill", asker)
    run("focus", pane)
    t.send(b" ", 0.3)
    plain.read(0.3)
    check("a terminal without pictures gets none", b"over" in plain.seen and b"_Ga=" not in plain.seen)
    t.seen = b""
    run("kill", pane)
    check("the terminal forgets it with its pane", t.until(lambda: b"_Ga=d,d=I," in t.seen), t.seen[-300:])
    run("view", "world")
    check("the town is sharp in a pane", t.until(lambda: b"_Ga=t,f=100" in t.seen))
    t.seen = b""
    t.send(b"\x02d", 0.5)
    check("nothing stays behind", b"_Ga=d,d=A" in t.seen, t.seen[-300:])
    run("stop", "--yes")
    os.close(plain.fd)


def views():
    """What can go wrong around a view, in a session of its own."""
    program = shutil.copy(BINARY, HOME + "/replaced")
    lone = lambda *args: subprocess.run([program, "-s", "lone", *args], capture_output=True, text=True, env=ENV, timeout=30)
    there = lambda: json.loads(lone("list", "--json").stdout or "[]")
    first = lone("new", "--", "sleep", "600").stdout.strip()
    # As an installation does it: another file under the same name.
    shutil.copy(BINARY, program + ".new")
    os.replace(program + ".new", program)
    code = lone("view", "world").returncode
    check("a view opens after the program was replaced", code == 0 and [p["title"] for p in there()].count("world") == 1, there())

    pid, small = pty.fork()
    if pid == 0:
        time.sleep(0.1)
        os.execve(program, [program, "-s", "lone", "world"], ENV)
    fcntl.ioctl(small, termios.TIOCSWINSZ, struct.pack("HHHH", 4, 80, 0, 0))
    seen = b""
    end = time.time() + 3
    while time.time() < end and b"no room" not in seen:
        if select.select([small], [], [], 0.1)[0]:
            try:
                seen += os.read(small, 65536)
            except OSError:
                break
    check("a small terminal has no room for the world", b"no room" in seen, seen[-300:])
    os.write(small, b"q")
    os.waitpid(pid, 0)
    os.close(small)

    # A watcher that reads nothing for a while still hears the newest in the end.
    command = int(re.search(r"K_COMMAND: u8 = (\d+)", open(os.path.dirname(os.path.abspath(__file__)) + "/../wire/frames.blood").read())[1])
    body = json.dumps({"version": 1, "cmd": "watch"}).encode()
    with socket.socket(socket.AF_UNIX) as slow:
        slow.connect(HOME + "/run/lone.sock")
        slow.sendall(struct.pack("<IB", len(body) + 1, command) + body)
        deep = HOME + "/" + "/".join(["d" * 200] * 4)
        os.makedirs(deep)
        for _ in range(40):
            lone("new", "--cwd", deep, "--", "sleep", "600")
        for n in range(12):
            lone("rename", first, f"name{n}")
            time.sleep(0.1)
        lone("rename", first, "the last one")
        time.sleep(0.3)
        got = b""
        slow.settimeout(1.5)
        try:
            while part := slow.recv(65536):
                got += part
        except TimeoutError:
            pass
    check("a slow watcher hears the newest", b"the last one" in got, (len(got), got[-200:]))

    for p in there():
        if p["title"] != "world":
            lone("kill", str(p["id"]))
    check("only the view is left", until(lambda: [p["title"] for p in there()] == ["world"]), there())
    code = lone("view", "bad").returncode
    check("a view that cannot start does not end the session", code == 1 and [p["title"] for p in there()] == ["world"], there())
    lone("stop", "--yes")


def until(test, seconds=5):
    end = time.time() + seconds
    while time.time() < end:
        if test():
            return True
        time.sleep(0.05)
    return bool(test())


def slow_disk():
    compiler = shutil.which("cc") or shutil.which("clang")
    if not sys.platform.startswith("linux") or not compiler:
        print("skip  a slow disk holds nobody up (needs Linux and a C compiler)", flush=True)
        return
    with open(HOME + "/slow.c", "w") as f:
        f.write(SLOW)
    subprocess.run([compiler, "-shared", "-fPIC", "-o", HOME + "/slow.so", HOME + "/slow.c", "-ldl"], check=True)
    slow = lambda *args: run("-s", "slow", *args, env={"LD_PRELOAD": HOME + "/slow.so"})

    def saved():
        try:
            with open(HOME + "/state/plasmux/slow.json") as f:
                return f.read()
        except FileNotFoundError:
            return ""

    def comes(text):
        end = time.time() + 8
        while text not in saved() and time.time() < end:
            time.sleep(0.02)
        return text in saved()

    try:
        pane = slow("new", "--", "sleep", "60")[1].strip()
        check("saves the layout", comes('"panes"'), saved())
        slow("rename", pane, "first")
        start = time.time()
        listed = slow("list")[1]
        took = time.time() - start
        check("a slow disk holds nobody up", "first" in listed and took < 0.5 and "first" not in saved(), (took, listed, saved()))
        # Comes while the one before is still on its way.
        slow("rename", pane, "second")
        check("and gets the last change too", comes("second"), saved())
    finally:
        slow("stop")


def late_servers():
    """A server that starts only after its session was stopped has nothing to do, and has to end."""
    start = time.time()
    late = {name: subprocess.Popen([BINARY, "-s", name, "server"], env=ENV, stderr=subprocess.DEVNULL) for name in ("unmet", "met")}
    took = {}
    try:
        while run("-s", "met", "list")[0] != 0 and time.time() < start + 5:
            time.sleep(0.02)
        while len(took) < 2 and time.time() < start + 20:
            took.update({name: time.time() - start for name, p in late.items() if name not in took and p.poll() is not None})
            time.sleep(0.05)
        check("a server that no client finds ends soon", took.get("unmet", 99) < 8, took)
        check("one that a client only asked something ends too", took.get("met", 0) > 8, took)
    finally:
        for p in late.values():
            p.kill()
            p.wait()


try:
    main()
    messages()
    pictures()


    views()
    slow_disk()
    late_servers()
finally:
    run("stop")
    # After a failure something may be left, and the two would go on replacing each other.
    left = [pid for session in ("main", "mail") for role in ("holder", "server") for pid in role_pids(role, session)]
    for sig in (signal.SIGSTOP, signal.SIGKILL):
        for pid in left:
            os.kill(pid, sig)
    shutil.rmtree(HOME, ignore_errors=True)
print("failed: " + ", ".join(failures) if failures else "all passed")
sys.exit(1 if failures else 0)
