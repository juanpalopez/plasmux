# Changelog

What changed for people who use plasmux. Versions follow [Semantic Versioning](https://semver.org), as described in [docs/RELEASING.md](docs/RELEASING.md).

Each version groups its changes under Breaking, Added, Changed, Fixed and Security, and leaves out the empty ones.

## [Unreleased]

## [0.4.0] - 2026-12-31

### Added

- `ctrl-b` and then `W` shows your agents as heroes in a small RPG town. They walk to where their state belongs: the forge while they work, the fountain when they need you, a treasure chest when they are done. Enter or a click goes to an agent's pane. `plasmux world` shows the town in any other terminal window. It is drawn with real pictures where the terminal can show them, such as Kitty and Ghostty.
- Views of your own: any program can take the town's place. Put it in `~/.config/plasmux/views/NAME/run` and choose it with `plasmux view NAME`. `plasmux watch` gives it every pane and agent as JSON, again after each change. The guide says how, and `examples/views/party` is one to start from.
- Programs can show pictures in their panes, in terminals that understand the Kitty graphics protocol.
- `plasmux list --json` also tells each pane's program and git branch, whether it is an agent, and how long it has been in its state.
- `plasmux tell PANE TEXT` lets agents write to each other. A message arrives with the sender's pane number, so the other agent can answer. It waits while that agent works, and never answers a question that is meant for you or lands in a line you are typing. It reaches agents in the same folder; `--all` reaches the rest.

### Fixed

- A background server with no panes no longer stays behind. One that a command such as `plasmux list` had asked something could stay until you stopped it, and one that started just after `plasmux stop` stayed for 10 seconds. It now ends after 3 seconds if nothing connects to it.
- `ctrl-j` reaches programs as itself and no longer as enter, so it starts a new line in agents that use it for that.

## [0.3.1] - 2026-12-30

### Changed

- `plasmux upgrade` says plainly when you already have the latest version.
- `plasmux stop` shows which programs still run and asks before it ends them, because it also forgets the session's tabs, splits and folders. `plasmux stop --yes` skips the question. Scripts that run without a terminal are not asked.

### Fixed

- A busy disk no longer holds up what you type. Saving the layout, after you open, move or rename something, could stop every pane for up to half a second.
- On a Mac, closing a pane that came back after a crash or an upgrade now also ends the jobs that run in its background.

## [0.3.0] - 2026-12-30

### Added

- `plasmux ssh HOST` opens or rejoins a session on another machine, over your own `ssh`. It comes back by itself when the link drops, and in a pane it shows how the far agents are doing in the sidebar here. plasmux opens no network port for it.
- Search every open pane at once, history included, with `ctrl-b` and then `f`, the key tmux uses to find text. Enter goes to the line.
- `plasmux search TEXT` does the same for scripts and agents. Inside a pane it covers the panes of the same folder, and `--all` covers the rest.
- `plasmux upgrade` installs the latest release and moves open sessions to it while their programs run on, with their history and exit codes. A session that 0.2.0 or older started cannot move; it stays as it is until `plasmux stop`.
- `plasmux wait` carries on when the background server crashes or is upgraded.

## [0.2.0] - 2026-12-28

### Added

- The sidebar can be made wider or narrower: drag the line beside it, or use `+` and `_`. The session remembers it.
- A sound when an agent is done, fails or needs you, unless you are looking at it. `plasmux sound` changes it or turns it off.

### Fixed

- Dragging to select while the window is too small to show the pane no longer stops the server.

## [0.1.0] - 2026-12-28

### Added

- Sessions that keep running in the background, with tabs, split panes, zoom and tmux's keys.
- The last pane, swapping both ways and moving a pane to its own tab, on tmux's keys. The sidebar is on `b`.
- A title over each pane with its state, name and folder, and a sidebar with the most urgent agents first and each tab's git branch.
- A list on `w` that finds any pane or agent, with search and a filter for each state.
- Seven themes, chosen with `plasmux theme` or `T`. One keeps your terminal's own colours.
- One pane at a time on a screen narrower than 64 columns.
- Mouse support, copy mode with search, 10,000 lines of history per pane, and the system clipboard.
- A sidebar that shows which agents are working, blocked or done, and a key that goes to the one that has waited longest.
- Commands to open, read, type into, wait for and close panes from a script or an agent.
- `plasmux hooks install` and `remove`, for the states of OpenCode and of older versions of Claude Code. Current Claude Code and Codex need no setup.
- An agent's state clears when the agent exits. A result that nobody has seen yet stays until someone looks.
- `--json` on every command, and documented exit codes.
- Every key and the prefix can be changed in `~/.config/plasmux/keys`; `plasmux keys` prints the file to start from.
- `plasmux skill` to teach an agent the commands.
- Programs, tabs and splits survive a crash of the background server, and an open window comes back by itself. A second small process keeps the terminals open meanwhile. A program that ends after a crash reports exit code 255.
- Tabs, splits and folders come back after a restart.
- Typing stays quick beside a pane that prints without pause, and memory goes back to the system once long output has settled.
- An install script for Linux (x86-64 and arm64) and Apple silicon, which checks what it downloads.
