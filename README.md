<h1 align="center"><img src="docs/brand/readme-banner.svg" alt="plasmux" width="100%"></h1>

<p align="center"><b>A terminal multiplexer written in <a href="https://blood-lang.org">Blood</a>.</b></p>

> [!WARNING]
> plasmux is young and has had little use outside its own tests. Blood itself is pre-alpha. Expect rough edges.

## Goals

plasmux aims to compete with Rex, Orca and Herdr on:

- **Speed:** low latency from keypress to screen, and fast output.
- **Footprint:** less CPU, less memory and a smaller install.
- **Features:** everything people expect from a modern multiplexer.

The approach follows [Blood Browser](https://github.com/context-dot-dev/blood-browser): write it from scratch in Blood, ship one small file, and publish benchmarks that anyone can run again. The [benchmark](bench/README.md) compares it with tmux, GNU screen, Herdr and Zellij, and the [results](bench/RESULTS.md) include what plasmux loses.

## What works

- Tabs and split panes, with tmux's keys, the mouse, zoom and resizing.
- Sessions run in the background. Close the terminal or detach, and everything keeps running.
- A sidebar shows which agents are working, blocked or done. One key goes to the one that has waited longest.
- Commands let scripts and agents open panes, read them, type into them and wait for them.
- Sessions on other machines over your own `ssh`, with `plasmux ssh HOST`. They come back by themselves after a dropped link.
- One search across every open pane and its history.
- Copy mode with vi keys and search, 10,000 lines of history, and the system clipboard.
- Programs keep running if the background server crashes. A new server takes over, with the last 200 lines of each pane's history.
- Tabs, splits and folders come back after a restart of the computer. The programs in them do not.

The guide has the [known limits](docs/GUIDE.md#known-limits).

## Install

On Linux (x86-64 or arm64) or macOS 15+ with Apple silicon:

```sh
curl -fsSL https://juanpalopez.github.io/plasmux/install.sh | sh
```

It puts `plasmux` in `~/.local/bin`, after checking the download's SHA-256. Before it, `export PLASMUX_VERSION=0.1.0` picks a version and `export PLASMUX_INSTALL_DIR=...` another directory. You can also [read the script](docs/install.sh) first, or take a file from the [releases](https://github.com/juanpalopez/plasmux/releases). [What it needs](docs/RELEASING.md#what-the-programs-need).

`plasmux upgrade` installs the latest release and moves open sessions to it, with their programs still running. It needs 0.3 or later: from 0.2.0, run the command above again, and `plasmux stop` when its programs may end.

## Build from source

You need Blood 0.0.26 and Clang 16 or newer, on Linux (x86-64 or arm64) or macOS 15+ with Apple silicon. See [Blood's install instructions](https://github.com/anomalyco/blood#get-started).

```sh
blood pkg fetch
mkdir -p out
blood build -o out/plasmux --release --opt z
./out/plasmux
```

## Use

**[The guide](docs/GUIDE.md)** covers every key, command and setting. The [documentation site](https://plasmux.bloodpkgs.org/) has it for the latest release, with a search and a reference of the code. In short:

Run `plasmux` to open your session and again to come back to it. `plasmux -s work` keeps a second, separate one. Inside, press `ctrl-b` and then:

| Key | Does |
| --- | --- |
| `c`, `n`, `p`, `1` to `9` | new tab, next, previous, go to a tab |
| `%`, `"` | split side by side, split one above the other |
| arrows or `h` `j` `k` `l` | move between panes (`ctrl-arrows` resize) |
| `z`, `x`, `&` | zoom, close the pane, close the tab |
| `w` | find a pane or an agent in a list, blocked ones first |
| `f` | search the text of every pane |
| `W` | see your agents at work in a small RPG town, or in [a view that you made](docs/GUIDE.md#views-of-your-own) |
| `a` | go to the agent that has waited for you the longest |
| `[` or page up, `]` | copy mode, paste |
| `b`, `T`, `,` | sidebar on or off, next theme, rename the tab |
| `o`, `;` | next pane, last pane |
| `{`, `}`, `!` | swap with the previous or next pane, move the pane to its own tab |
| `d`, `?` | detach, show all keys |

`plasmux keys` prints every key. To change some, or the prefix, save its output as `~/.config/plasmux/keys`, edit it and run `plasmux keys load`.

From a script, or from an agent in a pane:

```sh
pane=$(plasmux new --right --name tests -- npm test)
plasmux read "$pane" --lines 100
plasmux wait "$pane" --exit --timeout 600
plasmux list --json
plasmux tell 3 "the tests pass again"   # a message for the agent in pane 3
```

`plasmux --help` lists every command, and [the guide](docs/GUIDE.md#commands) explains them.

### Themes

`plasmux theme` lists them and `plasmux theme icefish` changes to one, for the open session and for every later one. `terminal` keeps your terminal's own colours.

### Agent states

Current versions of Claude Code and Codex report their state by themselves (OSC 7501), so they need no setup. For OpenCode 1, run `plasmux hooks install opencode`. An older Claude Code needs `plasmux hooks install claude`, which adds hooks to its settings and leaves the rest alone; `plasmux hooks remove` takes them out again. `plasmux skill` prints instructions that teach an agent to use other panes.

## Develop

```sh
blood test     # while you work
blood check    # before you commit
blood lint
python3 e2e/drive.py out/plasmux   # drives the built program in a terminal
```

Blood is pre-alpha and changes without backward compatibility, so `package.blood` pins the compiler version.

See [CONTRIBUTING.md](CONTRIBUTING.md) to help out. The logo files and colours are in [docs/brand](docs/brand/BRAND.md).

## License

[MIT](LICENSE)
