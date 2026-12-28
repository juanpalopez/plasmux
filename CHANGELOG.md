# Changelog

What changed for people who use plasmux. Versions follow [Semantic Versioning](https://semver.org), as described in [docs/RELEASING.md](docs/RELEASING.md).

Each version groups its changes under Breaking, Added, Changed, Fixed and Security, and leaves out the empty ones.

## [Unreleased]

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
- `plasmux hooks claude` for Claude Code's states, and `plasmux skill` to teach an agent the commands.
- Programs, tabs and splits survive a crash of the background server, and an open window comes back by itself. A second small process keeps the terminals open meanwhile. A program that ends after a crash reports exit code 255.
- Tabs, splits and folders come back after a restart.
- Typing stays quick beside a pane that prints without pause, and memory goes back to the system once long output has settled.
