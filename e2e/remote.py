#!/usr/bin/env python3
"""Drives `plasmux ssh` against a real sshd on this machine, through a link that it can cut or freeze.

usage: python3 e2e/remote.py out/plasmux

Needs Python's standard library and OpenSSH's ssh, sshd, ssh-keygen and ssh-agent. The sshd listens on
127.0.0.1 only, takes one key made for this run, and works in a home folder of its own. Your own ssh
settings are not read.
"""

import base64
import fcntl
import getpass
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

ROOT = os.path.realpath(tempfile.mkdtemp(prefix="plasmux-far-", dir="/tmp"))
os.chmod(ROOT, 0o700)
NEAR, FAR, BIN = ROOT + "/near", ROOT + "/far", ROOT + "/bin"
for d in (NEAR, FAR + "/.local/bin", BIN):
    os.makedirs(d)
PLASMUX = shutil.copy(sys.argv[1], NEAR + "/plasmux")
INSTALLED = FAR + "/.local/bin/plasmux"
shutil.copy(sys.argv[1], INSTALLED)
SSH, SSHD = shutil.which("ssh"), shutil.which("sshd") or "/usr/sbin/sshd"
PREFIX = b"\x02"
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("PLASMUX", "SSH_"))}
ENV.update(
    HOME=NEAR, SHELL="/bin/sh", PS1="near$ ", TERM="xterm-256color", COLORTERM="truecolor",
    PATH=BIN + ":" + os.environ["PATH"], PLASMUX_SOCKET_DIR=NEAR + "/run",
    XDG_STATE_HOME=NEAR + "/state", XDG_CONFIG_HOME=NEAR + "/config",
    # Leaves the clipboard of the Mac it runs on alone.
    SSH_CONNECTION="test",
)
FAR_ENV = {**ENV, "HOME": FAR, "PLASMUX_SOCKET_DIR": FAR + "/run", "XDG_STATE_HOME": FAR + "/state", "XDG_CONFIG_HOME": FAR + "/config"}
failures = []


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name, flush=True)
    if not ok:
        failures.append(name)
        print("      " + repr(detail)[:1500], flush=True)


def write(path, text, mode=0o600):
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, mode)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Cable:
    """Carries bytes to sshd, until told not to."""

    def __init__(self, to):
        self.to, self.up, self.frozen, self.pairs, self.carried, self.tries = to, True, False, [], 0, 0
        self.door = socket.create_server(("127.0.0.1", 0))
        self.port = self.door.getsockname()[1]
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while True:
            near, _ = self.door.accept()
            self.tries += 1
            if not self.up:
                near.close()
                continue
            far = socket.create_connection(("127.0.0.1", self.to))
            self.pairs.append((near, far))
            for a, b in ((near, far), (far, near)):
                threading.Thread(target=self.carry, args=(a, b), daemon=True).start()

    def carry(self, a, b):
        try:
            while data := a.recv(65536):
                while self.frozen:
                    time.sleep(0.05)
                self.carried += len(data)
                b.sendall(data)
        except OSError:
            pass
        for s in (a, b):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def cut(self):
        self.up = False
        for pair in self.pairs:
            for s in pair:
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
        self.pairs = []


class Terminal:
    def __init__(self, *args, env=None, cols=110, rows=30):
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            time.sleep(0.1)
            os.execve(PLASMUX, [PLASMUX, *args], {**ENV, **(env or {})})
        fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        self.seen, self.open = b"", True

    def read(self, seconds=0.3):
        end = time.time() + seconds
        while self.open and (left := end - time.time()) > 0:
            if select.select([self.fd], [], [], left)[0]:
                try:
                    data = os.read(self.fd, 65536)
                except OSError:
                    data = b""
                self.open = data != b""
                self.seen += data

    def send(self, data, seconds=0.3):
        os.write(self.fd, data)
        self.read(seconds)

    def until(self, test, seconds=10):
        end = time.time() + seconds
        while time.time() < end:
            if test():
                return True
            self.read(0.05)
            if not self.open:
                break
        return bool(test())

    def shows(self, text, seconds=10):
        return self.until(lambda: text in self.seen, seconds)

    def code(self):
        self.until(lambda: not self.open, 5)
        return os.waitstatus_to_exitcode(os.waitpid(self.pid, 0)[1])


def run(*args, far=False, env=None):
    r = subprocess.run(
        [INSTALLED if far else PLASMUX, *args], capture_output=True, text=True,
        env={**(FAR_ENV if far else ENV), **(env or {})}, timeout=30,
    )
    return r.returncode, r.stdout, r.stderr


def far_screen(pane=1):
    return run("read", str(pane), "--lines", "200", far=True)[1]


def near_panes():
    code, out, _ = run("list", "--json")
    return json.loads(out) if code == 0 else []


def ours():
    out = subprocess.run(["ps", "-axo", "pid=,stat=,args="], capture_output=True, text=True).stdout
    for line in out.splitlines():
        pid, stat, args = line.split(None, 2)
        if ROOT in args and not stat.startswith("Z"):
            yield int(pid), args


def relays():
    return [pid for pid, args in ours() if args.startswith("plasmux -s") and " relay" in args or "/plasmux -s" in args and " relay" in args]


def make_newer():
    """Installs a newer version on the far side. Returns the old and the new number."""
    old = run("--version", far=True)[1].split()[1]
    new = "9" + old[1:]
    with open(INSTALLED, "rb") as f:
        code = f.read()
    with open(INSTALLED + ".new", "wb") as f:
        f.write(code.replace(old.encode(), new.encode()))
    os.chmod(INSTALLED + ".new", 0o755)
    if sys.platform == "darwin":
        subprocess.run(["codesign", "-f", "-s", "-", INSTALLED + ".new"], check=True, capture_output=True)
    os.replace(INSTALLED + ".new", INSTALLED)
    return old, new


def copied(raw):
    return [base64.b64decode(c) for c in re.findall(rb"\x1b\]52;[^;]*;([A-Za-z0-9+/=]+)", raw)]


for key in ("host", "user"):
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", f"{ROOT}/{key}"], check=True)
shutil.copy(ROOT + "/user.pub", ROOT + "/allowed")
PORT = free_port()
CABLE = Cable(PORT)
# What the far machine runs a command with, wherever the test itself runs.
write(ROOT + "/far.sh", "#!/bin/sh\n" + "".join(
    f"export {k}='{FAR_ENV[k]}'\n" for k in ("HOME", "SHELL", "PLASMUX_SOCKET_DIR", "XDG_STATE_HOME", "XDG_CONFIG_HOME")
) + "export PS1='far$ '\ncat \"$HOME/greeting\" 2>/dev/null\nexec /bin/sh -c \"$SSH_ORIGINAL_COMMAND\"\n", 0o700)
write(ROOT + "/sshd.conf", f"""
ListenAddress 127.0.0.1
Port {PORT}
HostKey {ROOT}/host
AuthorizedKeysFile {ROOT}/allowed
PidFile {ROOT}/sshd.pid
StrictModes no
UsePAM no
PasswordAuthentication no
KbdInteractiveAuthentication no
AllowAgentForwarding yes
ForceCommand {ROOT}/far.sh
""")
with open(ROOT + "/host.pub") as f:
    write(ROOT + "/known", "".join(f"{name} {' '.join(f.read().split()[:2])}\n" for name in ("farhost",)))
write(ROOT + "/ssh.conf", f"""
Host far far-agent far-quiet
  HostName 127.0.0.1
  Port {CABLE.port}
  User {getpass.getuser()}
  IdentityFile {ROOT}/user
  IdentitiesOnly yes
  HostKeyAlias farhost
  UserKnownHostsFile {ROOT}/known
  StrictHostKeyChecking yes
Host far-agent
  ForwardAgent yes
Host nowhere
  HostName 127.0.0.1
  Port 1
""")
write(BIN + "/ssh", f"#!/bin/sh\nprintf '%s\\n' \"$*\" >>{ROOT}/calls\nexec {SSH} -F {ROOT}/ssh.conf \"$@\"\n", 0o700)
SERVER = subprocess.Popen([SSHD, "-D", "-e", "-f", ROOT + "/sshd.conf"], stderr=open(ROOT + "/sshd.log", "w"))


def calls():
    with open(ROOT + "/calls") as f:
        return f.read()


def main():
    time.sleep(0.5)
    # What it says before there is a session.
    code, out, err = run("ssh", "far")
    check("needs a terminal", code == 1 and "terminal" in err, err)
    code, out, err = run("ssh", "-oProxyCommand=touch /tmp/no")
    check("a name cannot be an option", code == 2, err)
    t = Terminal("ssh", "nowhere")
    check("says when there is no link", t.code() == 1 and b"refused" in t.seen and b"no link to nowhere" in t.seen, t.seen)
    os.rename(INSTALLED, INSTALLED + ".away")
    t = Terminal("ssh", "far")
    check("says how to install plasmux, and does not do it", t.code() == 1 and b"not installed on far" in t.seen and b"install.sh" in t.seen and not os.path.exists(INSTALLED), t.seen)
    write(INSTALLED, "#!/bin/sh\necho \"plasmux: 'relay' is not a command\" >&2\nexit 2\n", 0o700)
    t = Terminal("ssh", "far")
    check("says when the far one is too old", t.code() == 1 and b"too old" in t.seen, t.seen)
    write(INSTALLED, "#!/bin/sh\necho 'plasmux-relay 9 9.0.0'\ncat >/dev/null\n", 0o700)
    t = Terminal("ssh", "far")
    check("says when the far one is newer", t.code() == 1 and b"9.0.0 on far" in t.seen and b"update this one" in t.seen, t.seen)
    os.rename(INSTALLED + ".away", INSTALLED)

    # A session.
    write(FAR + "/greeting", "Welcome to the far machine\n\033]0;owned\007\n")
    t = Terminal("ssh", "far")
    check("opens a session there", t.shows(b"for keys"), (t.seen[-800:], open(ROOT + "/sshd.log").read()[-600:]))
    if failures:
        return
    check("starts nothing here", run("list")[0] == 1)
    check("the far login text is not drawn", b"Welcome" not in t.seen and b"owned" not in t.seen, t.seen[:500])
    t.send(b"echo m$((40+2))k; pwd\r")
    check("a typed command runs there", t.until(lambda: "m42k" in far_screen()), far_screen())
    check("in the home folder there", FAR in far_screen(), far_screen())
    check("this folder is not told", os.getcwd() == FAR or os.getcwd() not in far_screen())
    paste = b"x" * 300_000
    t.send(b"stty -echo; head -c 300001 | wc -c; stty echo\r", 1)
    os.set_blocking(t.fd, False)
    left = b"\x1b[200~" + b"\n".join(paste[i:i + 999] for i in range(0, len(paste), 1000)) + b"\n\x1b[201~"
    end = time.time() + 20
    while left and time.time() < end:
        try:
            left = left[os.write(t.fd, left):]
        except BlockingIOError:
            t.read(0.02)
    os.set_blocking(t.fd, True)
    check("a large paste arrives while the screen is drawn", not left, len(left))
    t.send(b"\x04\x04\x03\r", 1)
    t.send(b"stty sane\r", 0.5)
    check("and the shell answers after it", t.until(lambda: (t.send(b"echo al''ive\r", 0.3), "alive" in far_screen())[1]), far_screen()[-300:])

    # The clipboard.
    t.seen = b""
    t.send(b"printf '\\033]52;c;%s\\007' $(printf 'far text' | base64)\r", 1)
    check("a copy there lands here", b"far text" in copied(t.seen), t.seen[-600:])
    check("and is said", b"far put 8 characters on your clipboard" in t.seen, t.seen[-600:])
    t.seen = b""
    check("for a while", t.until(lambda: b"for keys" in t.seen, 5), t.seen[-300:])

    # A dropped link.
    t.send(b"clear\r", 0.5)
    t.seen = b""
    CABLE.cut()
    check("says when the link is lost", t.shows(b"Lost the link to far") or t.shows(b"No link to far"), t.seen[-500:])
    t.send(b"echo typed-while-away\r", 1.5)
    CABLE.up = True
    t.seen = b""
    check("comes back by itself", t.until(lambda: b"for keys" in t.seen, 15), t.seen[-500:])
    t.send(b"echo ba''ck\r")
    check("to the same shell", t.until(lambda: "back" in far_screen()), far_screen())
    check("without what was typed meanwhile", "typed-while-away" not in far_screen(), far_screen())
    check("asking for nothing when it does so by itself", "BatchMode=yes" in calls().splitlines()[-1], calls()[-400:])

    # A link that goes silent.
    CABLE.frozen, CABLE.up, began = True, False, time.time()
    t.seen = b""
    check("notices a silent link", t.until(lambda: b"ink to far" in t.seen, 25), t.seen[-300:])
    print(f"      after {time.time() - began:.0f} s", flush=True)
    CABLE.cut()
    CABLE.frozen, CABLE.up = False, True
    t.seen = b""
    check("and recovers", t.until(lambda: b"for keys" in t.seen, 40), t.seen[-300:])

    # A far server that crashes.
    for pid, args in list(ours()):
        if args.startswith(INSTALLED + " -s main server"):
            os.kill(pid, signal.SIGKILL)
    t.seen = b""
    check("outlives a crash of the far server", t.until(lambda: b"for keys" in t.seen, 15), t.seen[-300:])
    check("with the same shell", t.until(lambda: (t.send(b"echo st''ill\r"), "still" in far_screen())[1]), far_screen())

    # The far session moves to a new version, which is this one with another number in it.
    old, new = make_newer()
    t.seen = b""
    code, out, err = run("upgrade", "--sessions", far=True)
    check("the far session moves to a new version", code == 0 and f"went from {old} to {new}" in out, (code, out, err))
    check("and comes back here by itself", t.until(lambda: b"for keys" in t.seen, 15), t.seen[-300:])
    check("with the same shell too", t.until(lambda: (t.send(b"echo mo''ved\r"), "moved" in far_screen())[1]) and "still" in far_screen(), far_screen())

    # Leaving.
    t.seen = b""
    t.send(PREFIX + b"d")
    check("detaches", t.code() == 0 and b"run plasmux ssh far to come back" in t.seen, t.seen[-300:])
    check("ssh ends with it", not [a for _, a in ours() if a.startswith(SSH + " -F")], list(ours()))
    end = time.time() + 5
    while relays() and time.time() < end:
        time.sleep(0.1)
    check("and so does the relay", not relays(), list(ours()))
    t = Terminal("ssh", "--no-clipboard", "far")
    check("rejoins", t.shows(b"for keys") and len(json.loads(run("list", "--json", far=True)[1])) == 1, t.seen[-300:])
    t.seen = b""
    t.send(b"printf '\\033]52;c;%s\\007' $(printf 'far text' | base64)\r", 1)
    check("the clipboard can be turned off", not copied(t.seen) and b"tried to put" in t.seen, t.seen[-600:])
    CABLE.cut()
    t.shows(b"ink to far")
    t.send(b"\x03")
    check("ctrl-c leaves while there is no link", t.code() == 1 and b"goes back to it" in t.seen, t.seen[-300:])
    CABLE.up = True

    # The ssh agent, which each link brings along anew.
    agent = subprocess.Popen(["ssh-agent", "-D", "-a", ROOT + "/agent"], stdout=subprocess.DEVNULL)
    try:
        time.sleep(0.3)
        lent = {"SSH_AUTH_SOCK": ROOT + "/agent"}
        subprocess.run(["ssh-add", "-q", ROOT + "/user"], env={**ENV, **lent}, check=True, capture_output=True)
        t = Terminal("ssh", "far", env=lent)
        t.shows(b"for keys")
        t.send(PREFIX + b"c", 1)
        t.send(b"echo agent=[$SSH_AUTH_SOCK]\r")
        pane = json.loads(run("list", "--json", far=True)[1])[-1]["id"]
        check("an agent is not lent unless ssh is told to", t.until(lambda: "agent=[]" in far_screen(pane)), far_screen(pane))
        t.send(PREFIX + b"d")
        t.code()
        t = Terminal("ssh", "far-agent", env=lent)
        t.shows(b"for keys")
        t.send(PREFIX + b"c", 1)
        pane = json.loads(run("list", "--json", far=True)[1])[-1]["id"]
        t.send(b"ssh-add -l; echo asked=$?\r")
        check("a lent agent works in a new pane", t.until(lambda: "asked=0" in far_screen(pane)), far_screen(pane))
        t.seen = b""
        CABLE.cut()
        CABLE.up = True
        t.until(lambda: b"for keys" in t.seen, 15)
        t.send(b"clear; ssh-add -l; echo again=$?\r")
        check("and still does after the link came back", t.until(lambda: "again=0" in far_screen(pane)), far_screen(pane))
        t.send(PREFIX + b"d")
        t.code()
    finally:
        agent.terminate()

    # Inside a pane here.
    local = run("new", "--name", "remote", "--", PLASMUX, "ssh", "far")[1].strip()
    end = time.time() + 10

    def state():
        return next((p for p in near_panes() if p["id"] == int(local)), {})

    def becomes(want, seconds=8):
        end = time.time() + seconds
        while time.time() < end and state().get("state") != want:
            time.sleep(0.1)
        return state().get("state") == want

    run("wait", local, "--text", "for keys", "--timeout", "10")
    run("status", "blocked", "-m", "which database?", far=True, env={"PLASMUX_PANE": "1", "PLASMUX_SESSION": "main"})
    check("a far agent that waits shows in the sidebar here", becomes("blocked") and "which database?" in state()["message"], state())
    run("status", "working", far=True, env={"PLASMUX_PANE": "1", "PLASMUX_SESSION": "main"})
    check("and so does one that works", becomes("working"), state())
    CABLE.cut()
    check("nothing is claimed without a link", becomes("unknown"), state())
    CABLE.up = True
    check("until it is back", becomes("working", 15), state())

    # The far session ends while nobody can see it.
    CABLE.cut()
    time.sleep(0.5)
    run("stop", far=True)
    CABLE.up = True
    end = time.time() + 15
    while state() and time.time() < end:
        time.sleep(0.2)
    check("does not start a new session for one that ended", run("list", far=True)[0] == 1, run("list", far=True))


try:
    main()
finally:
    for far in (False, True):
        run("stop", far=far)
    SERVER.terminate()
    left = [pid for pid, _ in ours()]
    for sig in (signal.SIGSTOP, signal.SIGKILL):
        for pid in left:
            try:
                os.kill(pid, sig)
            except ProcessLookupError:
                pass
    shutil.rmtree(ROOT, ignore_errors=True)
print("failed: " + ", ".join(failures) if failures else "all passed")
sys.exit(1 if failures else 0)
