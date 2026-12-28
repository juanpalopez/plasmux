#!/bin/sh
# Installs plasmux from its GitHub releases, after checking the download's SHA-256.
#   curl -fsSL https://juanpalopez.github.io/plasmux/install.sh | sh
# GitHub Pages serves this file from docs/, so a change on main is live at once.
#   PLASMUX_VERSION      version to install, such as 0.1.0 (default: the latest stable release)
#   PLASMUX_INSTALL_DIR  where to put the program (default: ~/.local/bin)
#   PLASMUX_BASE_URL     where to download from instead, such as a mirror
set -eu

die() { printf 'plasmux-install: %s\n' "$*" >&2; exit 1; }

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d ' ' -f 1
}

# Everything runs from main, called on the last line, so a cut-off download does nothing.
main() {
  releases=https://github.com/juanpalopez/plasmux/releases
  version=${PLASMUX_VERSION:-}
  version=${version#v}
  case "$version" in
    "") base=$releases/latest/download ;;
    *[!0-9A-Za-z.-]*) die "'$version' is not a version" ;;
    *) base=$releases/download/v$version ;;
  esac
  base=${PLASMUX_BASE_URL:-$base}

  system=$(uname -sm)
  case "$system" in
    "Linux x86_64") name=plasmux-linux-x64 ;;
    "Linux aarch64") name=plasmux-linux-arm64 ;;
    "Darwin arm64") name=plasmux-macos-arm64 ;;
    *) die "there is no build for $system (only Linux x64, Linux arm64 and Apple silicon)" ;;
  esac

  dir=${PLASMUX_INSTALL_DIR:-${HOME:?}/.local/bin}
  work=$(mktemp -d)
  staged=
  trap 'rm -rf "$work"; [ -z "$staged" ] || rm -f "$staged"' EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM

  printf 'Downloading %s\n' "$name"
  for file in SHA256SUMS "$name.tar.gz"; do
    curl -fsSL --retry 3 -o "$work/$file" "$base/$file" || die "could not download $base/$file"
  done

  expected=$(awk -v file="$name.tar.gz" '$2 == file { print $1 }' "$work/SHA256SUMS")
  [ "${#expected}" -eq 64 ] || die "SHA256SUMS has no single entry for $name.tar.gz"
  actual=$(sha256_of "$work/$name.tar.gz")
  [ "$actual" = "$expected" ] || die "the SHA-256 of $name.tar.gz is $actual, expected $expected; nothing was installed"

  tar -xzf "$work/$name.tar.gz" -C "$work" "$name/plasmux"
  mkdir -p "$dir"
  [ ! -d "$dir/plasmux" ] || die "$dir/plasmux is a directory"
  staged=$(mktemp "$dir/.plasmux.XXXXXX")
  cat "$work/$name/plasmux" > "$staged"
  chmod 755 "$staged"
  # Run it before replacing anything, so an unsupported machine keeps the version it has.
  installed=$("$staged" --version) || die "the program does not run on this machine; see what it needs at https://github.com/juanpalopez/plasmux/blob/main/docs/RELEASING.md#what-the-programs-need"
  mv -f "$staged" "$dir/plasmux"
  staged=

  printf 'Installed %s to %s\n' "$installed" "$dir/plasmux"
  # shellcheck disable=SC2016  # $PATH is printed for the person to copy.
  case ":$PATH:" in
    *":$dir:"*) ;;
    *) printf 'Add it to your PATH:\n  export PATH="%s:$PATH"\n' "$dir" ;;
  esac
}

main
