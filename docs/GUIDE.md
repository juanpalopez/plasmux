# Using plasmux

[Quick start](#quick-start) · [Keys](#keys) · [Mouse](#mouse) · [Copy mode](#copy-mode) · [Search](#search-every-pane) · [Agents](#agents) · [Other machines](#other-machines) · [Commands](#commands) · [Settings](#settings) · [Known limits](#known-limits)

## Quick start

[Install plasmux](../README.md#install). Then:

1. Run `plasmux`. Your shell opens in a session.
2. Press `ctrl-b`, let go, then press `%` to split the screen. `ctrl-b` and an arrow moves between the two panes.
3. Start an agent in one of them, for example `claude`. The sidebar shows what it is doing.
4. Press `ctrl-b` and then `d` to leave. Everything keeps running.
5. Run `plasmux` again, from any terminal on the same machine, to come back.

`ctrl-b` and then `?` shows every key. A session ends when its last pane closes, or with `plasmux stop`.

`plasmux -s work` opens a second session called `work`, separate from the first. The first is called `main`.

## Keys

Press the prefix, `ctrl-b`, and then one of these. They are tmux's keys where tmux has one, except `l`, which moves right.

| Key | Does |
| --- | --- |
| `c` | new tab |
| `n`, `p`, `1` to `9` | next tab, previous tab, tab by number |
| `,` | rename the tab |
| `&` | close the tab |
| `%` or `\|` | split side by side |
| `"` or `-` | split one above the other |
| arrows, or `h` `j` `k` `l` | move between panes |
| `o`, `;` | next pane, the pane you were in before |
| `ctrl` or `shift` with an arrow | resize the pane |
| `{`, `}` | swap with the previous or the next pane |
| `!` | move the pane to its own tab |
| `z` | zoom the pane, and back |
| `x` | close the pane |
| `[` or page up, `]` | copy mode, paste |
| `w` | find a pane or an agent in a list |
| `f` | search the text of every pane |
| `W` | see your agents at work in a [small town](#the-world), or in [a view of your own](#views-of-your-own) |
| `a` | go to the agent that has waited for you the longest |
| `b` | sidebar on or off |
| `+`, `_` | wider or narrower sidebar |
| `T` | next theme |
| `d` | leave, with everything still running |
| `?` | show the keys |
| `ctrl-b` | send `ctrl-b` to the program |

In the list that `w` opens, move with the arrows or `j` and `k`, and press enter to go there. `/` searches. `b`, `w`, `d` and `i` show only blocked, working, done or idle agents, and `a` shows all again. `q` or escape closes it.

To change keys, see [Settings](#settings).

## Mouse

- Click a pane, a tab, or an agent in the sidebar to go there.
- Drag the line between two panes to resize them, or the line beside the sidebar.
- Drag over text, or double-click a word, to copy it.
- The wheel scrolls back through history.

A program that uses the mouse itself, such as an editor, gets it. Hold shift to select text there instead. Some terminals keep shift for a selection of their own.

## Copy mode

`ctrl-b` and then `[`, or the wheel, scrolls back through up to 10,000 lines.

| Key | Does |
| --- | --- |
| arrows, or `h` `j` `k` `l`, `w`, `b` | move, by word with `w` and `b` |
| `0`, `$`, `g`, `G`, `H`, `M`, `L` | ends of the line, of the history and of the screen |
| page up, page down, `ctrl-u`, `ctrl-d` | a page, half a page |
| `/`, `?`, `n`, `N` | search down, search up, next match, the match before |
| `v`, `V`, `ctrl-v` | select text, whole lines, a block |
| `y` or enter | copy and leave |
| `q` or escape | leave |

Copied text goes to your computer's clipboard. Over SSH that needs a terminal that supports OSC 52, which most do and Apple's Terminal does not.

## Search every pane

`ctrl-b` and then `f` looks for text in all open panes, history included. Results appear as you type, for each pane the newest first. Move with the arrows or the wheel, and press enter or click to go to a line. That opens copy mode there, where `N` and `n` go to the matches after and before it. Capital letters make no difference.

It lists up to 50 lines a pane and counts the rest. The list is not updated while it is open. Nothing is saved: text that has left a pane's history, or whose pane has closed, cannot be found.

## Agents

The sidebar lists every agent, the most urgent first:

| Mark | State | Means |
| --- | --- | --- |
| `!` | blocked | it waits for you: a permission or a question |
| `✗` | failed | it stopped on an error |
| `✓` | done | it finished, and you have not looked yet |
| `●` | working | |
| `○` | idle | nothing to do |
| `?` | unknown | it has not said |

An agent that is done, fails or needs you makes a sound, unless you are looking at its pane. On a Mac that is one of the system's sounds, one for done and another for the rest. Elsewhere, and over SSH, it is your terminal's bell. `plasmux sound bell` uses the bell on a Mac too, and `plasmux sound off` turns all of it off.

plasmux shows what agents report and never guesses from their screen.

| Agent | What it needs |
| --- | --- |
| Claude Code, Codex | nothing, when up to date |
| OpenCode 1 | `plasmux hooks install opencode` once |
| An older Claude Code | `plasmux hooks install claude` once |
| Your own script or tool | `plasmux status working`, or [OSC 7501](https://mitchellh.com/writing/program-status-osc7501) |

`plasmux hooks` shows what is installed, and `plasmux hooks remove AGENT` undoes it. Your other settings stay as they are.

### The world

`ctrl-b` and then `W` opens a small town in a tab of its own, and the same keys close it and take you back. Every agent is a hero there, and walks to where its state belongs:

| The hero | The agent is |
| --- | --- |
| waits at the fountain and calls out | blocked |
| sits by the healer's tent | failed |
| cheers beside a treasure chest | done |
| hammers at an anvil by the forge | working |
| sits by the campfire | idle |
| is a grey ghost among the old stones | unknown |

Each program has a look of its own. The arrows or `h` `j` `k` `l` choose the nearest hero that way, tab the next one, and `a` the next one that needs you. The box below shows what that agent said. A name at the edge belongs to a hero who is out of sight. Enter or a click goes to the agent's pane, and `q` or escape closes the town. It is dusk there on a dark theme and day on a light one.

The town also runs in any other terminal window: `plasmux world` there keeps it in sight while you work here. In a terminal that [shows pictures](#pictures), such as Kitty or Ghostty, the town is sharp and you see much more of it. In other terminals it is drawn with coloured blocks. Without colours you see names and states.

### Pictures

Programs can show pictures in a pane when your terminal understands the Kitty graphics protocol, as Kitty and Ghostty do. plasmux moves, cuts and hides them together with their pane. A program can tell by the size of its terminal in pixels, which is 0 where no pictures can be shown.

### Views of your own

The town is a view, and you can add others: a view is any program that draws in a terminal, in any language. `W` opens the one you chose last.

```sh
cp -r examples/views/party ~/.config/plasmux/views/   # from a checkout of plasmux
plasmux view                # shows the views there are
plasmux view party          # opens this one, now and with ctrl-b W
plasmux view world          # goes back to the town
```

A view called NAME is the folder `~/.config/plasmux/views/NAME` with an executable file `run` in it. plasmux starts `run` in that folder, in a tab, and closes the tab when it ends. **A view runs with all your rights**, like any program you start, and plasmux does not check it. Read one that you got from someone else before you use it.

Three things are all a view needs, and the town uses nothing else:

- `plasmux watch` prints the session as one line of JSON, at the start and again after each change. It ends when the session does.
- `plasmux focus PANE` goes to an agent. `plasmux send`, `read` and the other [commands](#commands) work too.
- Its environment has `PLASMUX_BIN`, the program to run for these, and `PLASMUX_PANE`, its own number.

Each line of `watch` has the `session`, the name of the `theme`, whether anyone has the session `open`, and its `panes` in the order of the tabs:

```json
{"id":3,"tab":2,"title":"claude","cwd":"/home/me/shop","state":"blocked","message":"May I run the migration?",
 "pid":4312,"cols":120,"rows":40,"active":false,"program":"claude","branch":"main","agent":true,"state_ms":5200}
```

`agent` is true for a pane that is or was an agent, `active` for the one in front, and `state_ms` is how long it has been in its state. Later versions may add fields, so ignore those you do not know. Titles and messages come from the programs in the panes: take control characters out before you print them.

[examples/views/party](../examples/views/party/run) does all this in about 60 lines of Python.

### Agents that use plasmux

An agent can use plasmux too. `plasmux skill` prints instructions that teach it to open panes, read them and wait for them. For Claude Code:

```sh
mkdir -p ~/.claude/skills/plasmux
plasmux skill > ~/.claude/skills/plasmux/SKILL.md
```

### Agents that write to each other

`plasmux tell 3 "the endpoint now returns 401"` leaves a message for the agent in pane 3. With the skill above, agents do this themselves: ask one to check something with the agent in another pane.

- The message arrives as if typed, under a line that names the pane it came from and how to answer. plasmux finds the sender out from the system, not from what the sender says.
- An agent at rest gets it at once, and `tell` prints `delivered`. Otherwise it prints `waiting`, and the sidebar shows that messages wait. An agent that works gets them all together when it is done.
- A message is never the answer to a question that is meant for you: while an agent is blocked or has failed, messages wait. They also wait while a line you typed there has not been sent. If you deleted that line instead, press enter there.
- `tell` reaches agents in the same folder, one above it or one below it. `--all` reaches the rest.
- `plasmux wait 3` returns once the agent is done with the messages that waited too.
- It works for agents that report their state, and refuses a pane without one, or one where a shell script started it. Up to 20 messages of 16 KB each can wait for a pane. They survive a crash or an upgrade, and are dropped when the agent ends or starts a new session.

This guards against accidents, not against a hostile program: any program that runs as you can still `send` keys to any pane. An agent may also act on what another tells it, so its own permission settings still matter.

## Other machines

`plasmux ssh HOST` opens a session on another machine, or rejoins it. HOST is any name that plain `ssh` takes, so your keys, jump hosts and `~/.ssh/config` work as they do now. Install plasmux on that machine too. If it is missing or too old there, plasmux tells you the command and leaves the rest to you.

`ctrl-b` and then `d` leaves, and everything there keeps running. `plasmux -s work ssh HOST` opens a second session there.

**When the link drops**, plasmux says so across the top of the screen and connects again by itself, waiting longer each time, up to half a minute. Keys go nowhere until it is back. `ctrl-c` leaves. It gives up when `ssh` would have to ask you something, because repeated wrong logins can lock you out: run the command again yourself.

**In a pane**, a far session tells the sidebar here how its agents are doing: the one that needs you most. Press `ctrl-b` twice to send the prefix to the session inside.

**What the other machine can do here.** plasmux opens no network port and adds no encryption of its own: everything goes through your `ssh`. What comes back is treated as untrusted. The other machine can

- draw in this window, and ring or play the sound of an agent, once a second at most
- put text on your clipboard. plasmux says so each time, and `plasmux ssh --no-clipboard HOST` turns it off
- say what its agents are doing

It cannot run commands here, read your clipboard, type, or change your terminal's title. Your folder's name is not sent.

**SSH agent.** plasmux never turns on agent forwarding. If your own `ssh` settings do, new panes there use it, and still can after a reconnect. Anyone with your account on that machine can use a forwarded agent while you are connected, with or without plasmux.

## Commands

Commands work from any terminal. Inside a session they are about that session, elsewhere about `main` or the one named with `-s`. `plasmux list` shows the number of each pane, and `.` means the pane the command runs in.

| Command | Does |
| --- | --- |
| `list` | shows every pane, its state and its folder |
| `new [-- COMMAND ...]` | opens a tab and prints the pane's number. `--right` or `--down` splits instead, `--cwd DIR` and `--name NAME` set the folder and the name |
| `read PANE` | prints its screen; `--lines N` prints the last N lines, history included |
| `ssh HOST` | opens or rejoins a session on [another machine](#other-machines) |
| `search TEXT` | finds lines in every open pane, history included. Inside a pane it covers only panes in the same folder or below it, so that an agent does not come across the output of your other projects. `--all` covers the rest. This guards against accidents: any program that runs as you can still `read` any pane |
| `send PANE TEXT` | types text; `--enter` presses enter after it |
| `tell PANE TEXT` | leaves a message for [the agent there](#agents-that-write-to-each-other), once it is at rest. `--all` reaches agents in other folders |
| `wait PANE` | returns when the agent is blocked, done or failed. `--state idle,done` waits for other states, `--text TEXT` for text on the screen, `--exit` for the program to end. `--timeout SECONDS` sets a limit |
| `status STATE` | says what this pane is doing: `working`, `blocked`, `done`, `idle`, `failed` or `clear`. `-m TEXT` adds a message |
| `focus PANE`, `rename PANE NAME`, `kill PANE` | goes to a pane, names it, closes it |
| `view [NAME]`, `world`, `watch` | see [The world](#the-world) and [Views of your own](#views-of-your-own) |
| `theme [NAME]`, `sound [on\|bell\|off]`, `keys [load]`, `hooks`, `skill` | see [Settings](#settings) and [Agents](#agents) |
| `stop` | ends the session and every program in it, and forgets its tabs, splits and folders. In a terminal it first shows what still runs and asks; `--yes` skips that. A script without a terminal, and `--json`, are not asked |

This runs tests in a pane beside you and waits for the result:

```sh
pane=$(plasmux new --right --name tests -- npm test)
plasmux wait "$pane" --exit --timeout 600
echo "the tests ended with code $?"
```

`new` starts a session if there is none. The pane closes when its program ends, so read it before that, or start a shell and `send` the command to it.

**JSON.** Every command takes `--json`. `search` answers with `total` and up to 1,000 `hits`, each with its `pane`, `title`, `text` and `lines`, the number to give `read --lines` to see it. `list`, `theme`, `view` and `hooks` answer with a list, `tell` says whether the message was `delivered` yet, and the others answer with an object such as `{"ok":true,"pane":3}`. A failure is `{"ok":false,"error":"there is no pane 9"}`. After `--`, words belong to the text or the program: `plasmux send 3 -- --json`.

**Exit codes**

| Code | Means |
| --- | --- |
| 0 | done |
| 1 | it could not be done, for example because there is no such pane |
| 2 | the command was not understood |
| 124 | `--timeout` ran out |

`wait PANE --exit` exits with the program's own code.

## Settings

Settings are in `~/.config/plasmux`, or `$XDG_CONFIG_HOME/plasmux` if that is set. Without any, plasmux uses its defaults.

**Keys.** Start from the keys as they are:

```sh
mkdir -p ~/.config/plasmux
plasmux keys > ~/.config/plasmux/keys
```

Each line is a key and an action. Only the lines you change have to stay:

```
prefix ctrl-a
v split-right
s split-down
x none
```

`plasmux keys load` checks the file, names any line that is wrong, and uses the rest in the open session. New sessions read it by themselves. Keys can start with `ctrl-`, `alt-` or `shift-`. The keys of copy mode and of the list cannot be changed yet.

**Theme.** `plasmux theme` lists them: `plasma`, `artery`, `horseshoe`, `skink`, `peanut-worm`, `icefish` and `terminal`, which keeps your terminal's own colours. `plasmux theme icefish` changes to one, now and for later sessions.

**Files plasmux writes itself**

| Where | What |
| --- | --- |
| `~/.local/state/plasmux` | the tabs, splits and folders of each session, and a log. `$XDG_STATE_HOME` moves it |
| `/tmp/plasmux-<your user id>` | the sockets of open sessions, for your user only. `$PLASMUX_SOCKET_DIR` moves it |

## Upgrading

`plasmux upgrade` installs the latest release with the same checks as the install command, says what changed, and moves every open session to it. You can run it inside a pane.

- **What keeps going:** programs, tabs, splits, names, agent states, exit codes, a `plasmux wait` in progress, and the history. Only when all of it together is over 40 MB, or one pane's over 16 MB, the longest panes lose their oldest lines.
- **What does not:** copy mode, an open list and a zoomed pane close. A window that was open comes back by itself, and uses the new version fully once you detach and return.
- **If something is wrong:** a download that fails its check, or does not run on your machine, is not installed. A session that cannot move stays on its version, and the command says why and exits with 1.
- `plasmux upgrade --sessions` only moves the open sessions, for when you installed plasmux another way. A session started by 0.2.0 or older cannot move.
- plasmux never looks for a new version by itself.

## Known limits

- plasmux is young and has had little use outside its own tests. Blood, the language it is written in, is pre-alpha.
- Programs survive a crash of the background server, but not a restart of the computer. After that, tabs, splits and folders come back with new shells.
- After a crash each pane keeps only its last 200 lines of history, and a program that ends later reports exit code 255.
- A program downloaded with a browser is not signed for macOS, which may refuse to open it. The install command avoids this.
- It runs on Linux (x86-64 and arm64) and on macOS 15 or later with Apple silicon. Not on Windows or on Intel Macs.
- A link to another machine that goes silent is noticed after about 20 seconds. If `ssh` needs a password, plasmux cannot reconnect by itself, and says so. If your `ssh` settings share one connection between commands (`ControlMaster`), set `ServerAliveInterval 5` there too, or a silent link goes unnoticed.
- If two terminals show one session, both show the same tab, at the size of the one used last.
- In OpenCode 2, a preview, states do not work, because its plugins cannot tell which pane they are in.
- [Pictures](#pictures) in a pane do not cross to another machine with `plasmux ssh`, and are gone after an upgrade or a crash until the program draws them again. Only the first frame of an animation shows. Pictures placed with Unicode placeholders are not passed on. Programs are not told that Sixel works; one that sends it anyway has its picture shown, but text written over it does not erase it, only `clear` or scrolling does. With several terminals open, a picture shows in the one used last and in those with cells of the same size.
- History is 10,000 lines a pane, and cannot be changed.

Something else wrong? [Report it](https://github.com/juanpalopez/plasmux/issues), with the output of `plasmux --version` and what `~/.local/state/plasmux/main.log` says.
