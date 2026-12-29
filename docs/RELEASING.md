# Versions and releases

plasmux follows [Semantic Versioning 2.0.0](https://semver.org). Tags are `vX.Y.Z`.

## What a version promises

These are the public interface:

- commands, their flags, exit codes and any output documented for scripts
- the config file and the default keys
- the signals that agent hooks send
- saved sessions, which a newer version must still open

Speed, colours, wording for people and the Blood source code are not. Neither is the protocol between client and server, which has its own number in the code. When that number changes, a running session needs a restart to use the new version, so say so in the changelog. Open sessions move to a new version with `plasmux upgrade`, so what a server leaves for the next one (the holder's frames, `PaneNote`, `Over` and the saved layout) must stay readable by every later version.

| Change | Before 1.0 | From 1.0 |
| --- | --- | --- |
| Breaks the public interface | `0.X.0` | `X.0.0` |
| Adds a feature | `0.X.0` | `x.Y.0` |
| Only fixes | `0.x.Y` | `x.y.Z` |

- A release candidate is `X.Y.Z-rc.N`. GitHub marks it as a pre-release, and the install script skips it unless asked for it by version.
- 1.0.0 comes when the maintainer is ready to keep the public interface stable, not at a set date.
- A published version never changes. Fix a bad one with a new patch version.

## While working

A pull request that users will notice adds a line under "Unreleased" in [CHANGELOG.md](../CHANGELOG.md). It leaves the version alone; only a release changes that.

## Making a release

Only when the maintainer asks for it.

1. On a branch, run `sh tools/version.sh set 0.1.0`. It updates `package.blood`, `main.blood` and the changelog. After a release candidate, first copy its notes back under "Unreleased", so that the final version lists everything.
2. Open a pull request titled `chore: release 0.1.0`. The `release` workflow rehearses the whole release on it, without publishing. Merge it when it is green.
3. Start the [release workflow](https://github.com/juanpalopez/plasmux/actions/workflows/release.yml) on `main` with "publish" ticked.

The workflow tests and builds on Linux x64, Linux arm64 and Apple silicon, installs the result on each, signs a record of where the files were built, then creates the tag and the GitHub release with the changelog as its notes. If any step fails, nothing is published.

People install the latest release with this command. GitHub Pages serves the script from [docs/install.sh](install.sh), so a merge to `main` changes it for everyone at once.

```sh
curl -fsSL https://juanpalopez.github.io/plasmux/install.sh | sh
```

## What the programs need

- Linux with glibc 2.34 or newer (Ubuntu 22.04, Debian 12, RHEL 9), on an x86-64-v3 processor (Intel Haswell, AMD Zen or newer) or Armv8.2 with dot product
- macOS 15 or newer on Apple silicon

## Why it works this way

Checked in December 2026:

- [tmux](https://github.com/tmux/tmux/releases) uses `3.7`, then `3.7a`, `3.7b` for fixes. That is not semver, and says nothing about breaking changes.
- [Zellij](https://github.com/zellij-org/zellij/releases) and [Herdr](https://github.com/herdrdev/herdr/releases) use semver and are still below 1.0. Herdr has shipped breaking changes in patch releases, such as 0.7.5 and 0.9.2. plasmux allows them only in a minor one.
- [Orca](https://github.com/stablyai/orca/releases) publishes `-rc.N` builds, and [Herdr](https://github.com/herdrdev/herdr/releases) dated previews. plasmux takes the `-rc.N` form, only when there is something to try.
- Zellij starts its release from a pushed tag. plasmux creates the tag last, so a failed build never leaves a tag without files.
