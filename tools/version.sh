#!/bin/sh
# The plasmux version, in one place for people and CI. The rules are in docs/RELEASING.md.
#   tools/version.sh           print the version
#   tools/version.sh check     fail unless package.blood and main.blood agree on a valid version
#   tools/version.sh set VER   write VER to both files and date the "Unreleased" part of CHANGELOG.md
#   tools/version.sh notes     print this version's part of CHANGELOG.md
set -eu
cd "$(dirname "$0")/.."

die() { printf 'version: %s\n' "$*" >&2; exit 1; }

package_version() { sed -n 's/^    version: "\(.*\)"$/\1/p' package.blood; }
program_version() { sed -n 's/^pub const VERSION: str = "\(.*\)"$/\1/p' main.blood; }

# X.Y.Z or X.Y.Z-rc.N, with no leading zeros.
valid() {
  number='(0|[1-9][0-9]*)'
  printf '%s\n' "$1" | grep -Eqx "$number\.$number\.$number(-rc\.[1-9][0-9]*)?"
}

# Whether version $1 comes after $2. A release candidate comes before its final version.
newer() {
  printf '%s\n%s\n' "$1" "$2" | awk '
    { count = split($0, part, /[-.]+(rc\.)?/); if (count == 3) part[4] = 1e9
      for (i = 1; i <= 4; i++) field[NR, i] = part[i] + 0 }
    END {
      for (i = 1; i <= 4; i++) if (field[1, i] != field[2, i]) exit !(field[1, i] > field[2, i])
      exit 1
    }'
}

check() {
  in_package=$(package_version)
  in_program=$(program_version)
  valid "$in_package" || die "package.blood has '$in_package', expected X.Y.Z or X.Y.Z-rc.N"
  [ "$in_package" = "$in_program" ] || die "package.blood has '$in_package' but main.blood has '$in_program'"
}

notes() {
  awk -v heading="## [$1]" '
    /^## / { inside = (index($0, heading) == 1); next }
    inside && (started || NF) { started = 1; print }
  ' CHANGELOG.md
}

# Rewrites a file through a temporary one, because sed -i differs between Linux and macOS.
rewrite() {
  file=$1
  shift
  "$@" "$file" > "$file.new"
  cat "$file.new" > "$file"
  rm -f "$file.new"
}

case "${1:-}" in
  "") check; package_version ;;
  check) check; printf 'version %s\n' "$(package_version)" ;;
  notes)
    check
    text=$(notes "$(package_version)")
    [ -n "$text" ] || die "CHANGELOG.md has no notes for $(package_version)"
    printf '%s\n' "$text"
    ;;
  set)
    new=${2:-}
    valid "$new" || die "'$new' is not X.Y.Z or X.Y.Z-rc.N"
    check
    current=$(package_version)
    newer "$new" "$current" || die "$new does not come after $current"
    ! grep -Fq "## [$new]" CHANGELOG.md || die "CHANGELOG.md already has $new"
    [ -n "$(notes Unreleased)" ] || die "nothing is listed under Unreleased in CHANGELOG.md"
    rewrite package.blood sed "s/^    version: \".*\"$/    version: \"$new\"/"
    rewrite main.blood sed "s/^pub const VERSION: str = \".*\"$/pub const VERSION: str = \"$new\"/"
    rewrite CHANGELOG.md awk -v heading="## [$new] - $(date -u +%Y-%m-%d)" '
      { print }
      /^## \[Unreleased\]/ { print ""; print heading }
    '
    check
    printf 'version %s\n' "$new"
    ;;
  *) die "unknown command '$1'" ;;
esac
