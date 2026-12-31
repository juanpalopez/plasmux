#!/usr/bin/env python3
"""Upgrades a built plasmux while programs run in it, from a made-up release on this disk.

usage: python3 e2e/upgrade.py out/plasmux

The "new version" is the same program with another version number written into it. Needs only
Python's standard library and curl, no network, and never touches a session you have open.
"""

import fcntl
import hashlib
import json
import os
import platform
import pty
import re
import select
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tarfile
import tempfile
import termios
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.realpath(tempfile.mkdtemp(prefix="plasmux-upgrade-", dir="/tmp"))
os.chmod(HOME, 0o700)
os.mkdir(HOME + "/bin")
BINARY = shutil.copy(sys.argv[1], HOME + "/bin/plasmux")
OLD = subprocess.run([BINARY, "--version"], capture_output=True, text=True).stdout.split()[1]
NEW = "9" + OLD[1:]
ENV = {k: v for k, v in os.environ.items() if not k.startswith("PLASMUX")}
ENV.update(
    HOME=HOME,
    SHELL="/bin/sh",
    PS1="$ ",
    TERM="xterm-256color",
    PLASMUX_SOCKET_DIR=HOME + "/run",
    XDG_STATE_HOME=HOME + "/state",
    XDG_CONFIG_HOME=HOME + "/config",
    PLASMUX_VERSION=NEW,
    PLASMUX_BASE_URL="file://" + HOME + "/release",
)
failures = []


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name, flush=True)
    if not ok:
        failures.append(name)
        print("      " + repr(detail)[:1500], flush=True)


def run(*args):
    r = subprocess.run([BINARY, *args], capture_output=True, text=True, env=ENV, timeout=60)
    return r.returncode, r.stdout, r.stderr


def until(test, seconds=10):
    end = time.time() + seconds
    while time.time() < end:
        if test():
            return True
        time.sleep(0.05)
    return bool(test())


def panes():
    code, out, _ = run("list", "--json")
    return json.loads(out) if code == 0 else []


def places():
    return [(p["id"], p["tab"], p["title"], p["cols"], p["rows"], p["state"]) for p in panes()]


def pids(role):
    """This test's own processes that play `role`, zombies left out."""
    out = subprocess.run(["ps", "-axo", "pid=,stat=,args="], capture_output=True, text=True).stdout
    found = []
    for line in out.splitlines():
        pid, stat, args = line.split(None, 2)
        words = args.split()
        if words[0] == BINARY and role in words[1:4] and stat[0] != "Z":
            found.append(int(pid))
    return found


def zombies(parent):
    out = subprocess.run(["ps", "-axo", "ppid=,stat=,pid=,args="], capture_output=True, text=True).stdout
    return [line for line in out.splitlines() if line.split()[0] == str(parent) and line.split()[1][0] == "Z"]


def ask(request, seconds=30):
    """Sends one request as the program does. Returns the answer, or None when there is none."""
    body = json.dumps({"version": 1, **request}).encode()
    with socket.socket(socket.AF_UNIX) as c:
        c.settimeout(seconds)
        c.connect(HOME + "/run/main.sock")
        kind = int(re.search(r"K_COMMAND: u8 = (\d+)", open(HERE + "/wire/frames.blood").read())[1])
        c.sendall(struct.pack("<IB", len(body) + 1, kind) + body)
        got = b""
        while part := c.recv(65536):
            got += part
    return json.loads(got[5:]) if got else None


def make_release():
    system = {"Darwin": "macos"}.get(platform.system(), "linux")
    arch = {"x86_64": "x64"}.get(platform.machine(), "arm64")
    name = f"plasmux-{system}-{arch}"
    os.makedirs(HOME + f"/new/{name}")
    with open(BINARY, "rb") as f:
        code = f.read()
    changed = HOME + f"/new/{name}/plasmux"
    with open(changed, "wb") as f:
        f.write(code.replace(OLD.encode(), NEW.encode()))
    os.chmod(changed, 0o755)
    if system == "macos":
        subprocess.run(["codesign", "-f", "-s", "-", changed], check=True, capture_output=True)
    os.mkdir(HOME + "/release")
    archive = HOME + f"/release/{name}.tar.gz"
    with tarfile.open(archive, "w:gz") as t:
        t.add(HOME + f"/new/{name}", name)
    shutil.copy(HERE + "/docs/install.sh", HOME + "/release/install.sh")
    with open(archive, "rb") as f, open(HOME + "/release/SHA256SUMS", "w") as sums:
        sums.write(f"{hashlib.sha256(f.read()).hexdigest()}  {name}.tar.gz\n")
    return archive


COUNT = "import time\ni = 0\nwhile True:\n    i += 1\n    print('n%d.' % i, flush=True)\n    time.sleep(0.002)\n"


# A full-screen program, with history under it.
FULL = r"seq -f 'row %g.' 3000; printf '\033[?1049h\033[Hmenu'; read x; printf '\033[?1049l'; read x"


def main():
    archive = make_release()
    run("new", "--name", "shell")
    run("send", "1", f"kept=safe; export PATH={HOME}/bin:$PATH; seq -f 'line %g.' 5000", "--enter")
    run("wait", "1", "--text", "line 5000.", "--timeout", "10")
    ends = run("new", "--right", "--name", "ends", "--", "sh", "-c", "read x; exit 7")[1].strip()
    run("new", "--tab", "--name", "count", "--", sys.executable, "-c", COUNT)
    ended = run("new", "--tab", "--", "sh", "-c", "read x; exit 5")[1].strip()
    under = run("new", "--tab", "--name", "under", "--", "sh", "-c", FULL)[1].strip()
    run("wait", under, "--text", "menu", "--timeout", "10")
    run("send", ended, "", "--enter")
    check("a program ends before the upgrade", run("wait", ended, "--exit", "--timeout", "5")[0] == 5)
    subprocess.run([BINARY, "status", "working", "-p", ends], env=ENV)

    run("view", "world")
    run("focus", "1")
    follower = subprocess.Popen([BINARY, "watch"], env=ENV, stdout=subprocess.PIPE, text=True)
    follower.stdout.readline()

    # A person's window.
    pid, window = pty.fork()
    if pid == 0:
        os.execve(BINARY, [BINARY], ENV)
    fcntl.ioctl(window, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))
    seen = b""

    def look(seconds=0.3):
        nonlocal seen
        end = time.time() + seconds
        while (left := end - time.time()) > 0:
            if select.select([window], [], [], left)[0]:
                try:
                    seen += os.read(window, 65536)
                except OSError:
                    return

    look(1.5)
    before, server, holder = places(), pids("server"), pids("holder")
    check("one server and one holder", len(server) == len(holder) == 1, (server, holder))

    with open(archive, "rb") as f:
        good = f.read()
    with open(archive, "ab") as f:
        f.write(b"x")
    code, out, err = run("upgrade")
    check("a changed download is refused", code == 1 and "nothing was installed" in err and f"still have plasmux {OLD}" in err, (code, out, err))
    check("and the old version stays", run("--version")[1].split()[1] == OLD and pids("server") == server)
    with open(archive, "wb") as f:
        f.write(good)

    answer = ask({"cmd": "move", "text": "/nowhere/plasmux"})
    check("a program that is not there is refused", answer and not answer["ok"] and "could not start" in answer["error"], answer)
    check("and the session goes on", places() == before and pids("server") == server, (before, places()))

    waiting = subprocess.Popen([BINARY, "wait", ends, "--exit", "--timeout", "60"], env=ENV)
    time.sleep(0.3)
    seen = b""
    # Typed by a person, in a pane of the session that moves.
    run("send", "1", "plasmux upgrade", "--enter")
    done = until(lambda: "Session main went" in run("read", "1")[1], 30)
    text = run("read", "1")[1]
    check("upgrade says what it did", done and f"from {OLD} to {NEW}" in text, text)
    check("the new version is installed", run("--version")[1].split()[1] == NEW)
    check("and runs the session", (ask({"cmd": "version"}) or {}).get("text") == NEW)
    check("in the same process", pids("server") == server, (server, pids("server")))
    # A full-screen program has another size for a moment, so that it draws itself again.
    check("tabs, splits, names and states are as they were", until(lambda: places() == before), (before, places()))
    check("there is a new holder", until(lambda: len(pids("holder")) == 1 and pids("holder") != holder), (holder, pids("holder")))
    check("nothing is left waiting for its parent", until(lambda: not zombies(server[0])), zombies(server[0]))
    run("rename", "1", "after the move")
    heard = until(lambda: "after the move" in follower.stdout.readline())
    check("a watcher hears of the session as before", heard and follower.poll() is None)
    follower.kill()
    follower.communicate()
    worlds = lambda: [p["id"] for p in panes() if p["title"] == "world"]
    was = worlds()
    run("view", "world")
    check("the view is still known as one", len(was) == 1 and until(lambda: len(worlds()) == 1 and worlds() != was), (was, worlds()))
    look(1)
    check("the window comes back by itself", b"\x1b[2J" in seen and b"lost" not in seen and len(seen) > 500, seen[-300:])

    history = run("read", "1", "--lines", "9000")[1]
    check("all of the history is there", all(f"line {n}." in history for n in (1, 2500, 4999)), history[:300])
    run("send", "1", "echo $kept$((40+2))", "--enter")
    check("a shell keeps its variables", until(lambda: "safe42" in run("read", "1")[1]), run("read", "1")[1])
    count = next(str(p["id"]) for p in panes() if p["title"] == "count")
    run("send", under, "", "--enter")
    rows = lambda: run("read", under, "--lines", "9000")[1]
    check("nor the history under a full-screen program", until(lambda: "row 1." in rows() and "row 3000." in rows()), rows()[:300])
    counted = lambda: [int(n) for n in re.findall(r"^n(\d+)\.$", run("read", count, "--lines", "9000")[1], re.M)]
    check("a busy program goes on", until(lambda: len(counted()) > 500, 20), len(counted()))
    numbers = counted()
    check("no output is lost or doubled", all(b == a + 1 for a, b in zip(numbers, numbers[1:])), [(a, b) for a, b in zip(numbers, numbers[1:]) if b != a + 1])
    check("a wait goes on", waiting.poll() is None, waiting.poll())
    run("send", ends, "", "--enter")
    check("and hears the program's own exit code", waiting.wait(20) == 7, waiting.returncode)
    check("exit codes from before are still known", run("wait", ended, "--exit", "--timeout", "5")[0] == 5)
    check("a program that ended is let go", until(lambda: not zombies(server[0])), zombies(server[0]))
    if platform.system() == "Linux":
        locks = [p for p in os.listdir("/proc") if p.isdigit() and has_open(p, "/run/main.lock")]
        check("only the server has the lock", locks == [str(server[0])], locks)

    env = {**ENV, "PLASMUX_VERSION": "0.x"}
    r = subprocess.run([BINARY, "upgrade"], capture_output=True, text=True, env=env)
    check("a version that makes no sense is refused", r.returncode == 1 and "not a version" in r.stderr, r.stderr)
    check("a session is not moved to an older version", json.loads(subprocess.run([sys.argv[1], "upgrade", "--sessions", "--json"], capture_output=True, text=True, env=ENV).stdout)["sessions"] == [] and ask({"cmd": "version"})["text"] == NEW)
    check("another protocol can still ask", ask({"cmd": "version", "version": 99}).get("text") == NEW)
    code, out, _ = run("upgrade")
    check("there is nothing more to do", code == 0 and f"You already have plasmux {NEW}." in out and "Session" not in out, out)
    check("in JSON too", json.loads(run("upgrade", "--sessions", "--json")[1]) == {"ok": True, "error": "", "version": NEW, "sessions": []})

    # Killed soon after, the programs are still safe with the new holder.
    time.sleep(1)
    alive = [p["id"] for p in panes()]
    os.kill(server[0], signal.SIGKILL)
    check("programs outlive a crash after it", until(lambda: [p["id"] for p in panes()] == alive), (alive, panes()))
    time.sleep(1)
    # A program that starts and then ends at once leaves the holder to start the right one.
    check("a move to a broken program", ask({"cmd": "move", "text": shutil.which("false")}) is None)
    check("is made good", until(lambda: [p["id"] for p in panes()] == alive), (alive, panes()))
    waiting = subprocess.Popen([BINARY, "wait", "1", "--exit"], env=ENV, stderr=subprocess.PIPE, text=True)
    time.sleep(0.3)
    run("stop")
    check("a wait ends with its session", waiting.wait(5) == 1 and "session ended" in waiting.stderr.read())
    check("nothing is left running", until(lambda: not pids("server") and not pids("holder")), (pids("server"), pids("holder")))
    os.close(window)


def has_open(pid, end):
    try:
        return any(os.readlink(f"/proc/{pid}/fd/{fd}").endswith(end) and HOME in os.readlink(f"/proc/{pid}/fd/{fd}") for fd in os.listdir(f"/proc/{pid}/fd"))
    except OSError:
        return False


try:
    main()
finally:
    run("stop")
    left = pids("holder") + pids("server")
    for sig in (signal.SIGSTOP, signal.SIGKILL):
        for pid in left:
            os.kill(pid, sig)
    if failures and os.path.exists(HOME + "/state/plasmux/main.log"):
        print(open(HOME + "/state/plasmux/main.log").read()[-3000:])
    shutil.rmtree(HOME, ignore_errors=True)
print("failed: " + ", ".join(failures) if failures else "all passed")
sys.exit(1 if failures else 0)
