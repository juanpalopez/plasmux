# AGENTS.md

Rules for AI coding agents working on plasmux: a terminal multiplexer for coding agents, written in [Blood](https://github.com/anomalyco/blood). Human contributors: see [CONTRIBUTING.md](CONTRIBUTING.md). Where this file and the repo disagree, the repo wins; fix this file.

`CLAUDE.md` only imports this file. Add rules here, never there.

## Commands

Blood is pinned to the version in `package.blood`.

```sh
blood test                       # inner loop while editing
blood check                      # types and ownership, whole package
blood lint
mkdir -p out && blood build -o out/plasmux --release --opt z
./out/plasmux --version
python3 e2e/drive.py out/plasmux  # drives the built program in a real terminal
python3 e2e/upgrade.py out/plasmux # moves an open session to a made-up new version
python3 e2e/remote.py out/plasmux # plasmux ssh against a real sshd, over a link it cuts
python3 e2e/fuzz.py out/plasmux   # throws nonsense at it for 30 seconds
```

Before every push, run all of them. Before a release, `python3 e2e/soak.py out/plasmux` also runs 100 printing panes for a day; the `soak` workflow does it for up to 5 hours. CI runs the same steps on Linux x64, Linux arm64 and Apple silicon. State which platforms you tested yourself.

Learn the language from the installed toolchain, not from memory, because Blood is pre-alpha and changes often: `blood guide` for the language, `blood guide std` for the standard library, `blood guide list` for all topics.

The homepage is `docs/index.html`. After a change under `docs/`, run its own check, which CI repeats in Chromium, Firefox and WebKit:

```sh
cd tools/homepage && npm ci && npx playwright install chromium && node check.mjs chromium
```

## Workflow

- Never commit to `main`. It is protected: work on a branch, open a pull request, wait for green CI, squash merge.
- Branch name: `<type>/<short-kebab-description>`, for example `fix/lost-resize`. Types: `feat fix docs style refactor perf test build ci chore revert`.
- Pull request titles and commit subjects: `<type>(<optional scope>): <subject>`, lower-case subject, no final period, `!` after the type for a breaking change. The squash merge makes the title the commit on `main`.
- Keep a pull request to one change. Say what you verified and what you did not.
- Planned work lives in [issues](https://github.com/juanpalopez/plasmux/issues), grouped by [milestone](https://github.com/juanpalopez/plasmux/milestones). A pull request that completes one says `Closes #N`. Each issue has a "Done when" list: meet it or say what is missing.
- Versions follow semver. A change that users will notice adds a line under "Unreleased" in `CHANGELOG.md`. Only a release changes the version, as [docs/RELEASING.md](docs/RELEASING.md) describes.
- Do not merge, tag or publish a release unless the maintainer asks for it in the current session.
- Do not weaken a check to get green: no skipped test, silenced lint or dropped CI step without saying why in the pull request.
- Several agents may share a machine. Add files by name, never `git add -A`. Stop only processes you started, never by name pattern.

## Architecture

The code is in one folder per part of the program. Blood puts every file of a package in one namespace, `plasmux`, so files need no imports and a folder is only for people.

- `main.blood` starts one of the roles below, and `package.blood` lists the dependencies.
- `cli/` reads the command line and runs the commands that need no screen, `upgrade.blood` among them: it installs a release and moves open sessions to it.
- `client/` attaches a terminal. `remote/` does the same over `ssh`.
- `server/` is the background server: `state.blood` has its types, `loop.blood` the event loop, and `input.blood`, `mouse.blood`, `actions.blood` and `commands.blood` what clients ask of it.
- `holder/` is the holder and the server's side of it. `wire/` is the socket protocol.
- `draw/` has the layout, the themes and all drawing. `input/` has the keys and the key map. `panes/` has copy mode and search. `pictures/` makes pictures, sends them to terminals and places those of panes. `agents/` has agent states, hooks and the messages that agents send each other. None of these do I/O.
- `world/` is the built-in view of the agents, `plasmux world`; only its `play.blood` does I/O. `cli/watch.blood` feeds and opens views.
- `platform/` is what plasmux asks of the operating system.

Name a file after what is in it, and split one that holds two subjects. Do not add folders such as `util` or `common`, a `src` folder, or a file with its folder's name: this is Blood's own [style](https://github.com/anomalyco/blood/blob/main/docs/style.md).

- One binary, three roles: a background server owns shells, screens, layout and agent state. Clients attach, draw and detach. Closing a client never stops a program. A small holder keeps a copy of every open terminal and starts a new server if the server dies. An upgrade replaces both: the server becomes the new program in the same process, so versions must understand each other's holder frames, `PaneNote` and `Over`.
- The server runs one event loop on one thread. Add threads only when a benchmark shows the need. The one there is writes the layout file, because a busy disk took up to half a second for it. It lives inside a `scope` only while it writes: in a scope every wait ends once a second.
- An idle server sleeps with no timers. Do not add polling.
- Each pane gets a limited read per turn, and typed input goes first, so a noisy pane cannot delay another.
- Hidden panes are parsed but never drawn. Send clients only the rows that changed.
- Treat everything from a shell, a socket or a saved file as untrusted. Bad input must never stop the server, because a crash loses history and exit codes. The holder must never stop at all: keep it small, and never parse there what a pane printed.
- Remote access runs over the user's own `ssh`: `remote/ssh.blood` starts it here, `remote/relay.blood` relays bytes there, and `remote/rules.blood` decides what the far side may do. It may only draw, ring, report its state and offer clipboard text. Never act on anything else it sends. Do not use Blood's TLS or cryptography for it; they are unaudited.
- A view of the agents is a program in a pane that uses only `plasmux watch` and the other commands. The built-in one, `plasmux world`, gets no other way in: what it needs, everyone's view gets. Its pictures are ours, made by `tools/world/make.py`, which writes `world/art.blood`.
- Agent states come from explicit signals first. When unsure, show `unknown`; do not guess.

## Blood

- Look for an existing Blood package before writing one. `vt`, `pty`, `terminal` and `tui` cover much of what a multiplexer needs.
- Tests live next to the code in `*_tests.blood`. Every bug fix comes with a test that fails without it, and so does every crash that `e2e/fuzz.py` finds.
- Keep layout, protocol and state logic free of I/O so tests need no real terminal.
- Upgrade Blood in a pull request of its own.
- State the reason for each new dependency, and for each `allow_ffi: true`, in the pull request. It runs native code with the user's full privileges.

## Speed and footprint

- Measure before and after any change that claims to improve speed, memory, CPU or size.
- Never publish a number without the command that reproduces it, the machine, and the exact version of each program compared. Include results where plasmux loses.
- Do not call plasmux faster or smaller than another program until the benchmark shows it.

## Licensing and privacy

- plasmux is MIT. Do not copy code from a project with no license file or an incompatible license. This includes other multiplexers written in Blood: check first.
- Never commit real terminal recordings, agent transcripts, tokens or personal data. Test data must be synthetic or cleared for sharing.
