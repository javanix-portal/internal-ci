#!/bin/sh
# The one definition of "the changelog has an entry for this version" (Keep a Changelog headings: `## [X.Y.Z]`, optionally
# followed by a date). Used by the release workflows, by scripts/release.sh and by hand.
#
#   changelog.sh check <version> [file]   exit 1 unless the file has a non-empty section for the version
#   changelog.sh notes <version> [file]   print that section (without its heading), the text of the GitHub Release
#
# file defaults to CHANGELOG.md. A prerelease version (X.Y.Z-rc.1) may have no section: check only warns, notes prints nothing.
set -eu

cmd=${1:?usage: changelog.sh check|notes <version> [file]}
version=${2:?usage: changelog.sh check|notes <version> [file]}
file=${3:-CHANGELOG.md}

[ -f "$file" ] || { echo "error: $file not found" >&2; exit 1; }

section() {
  awk -v v="$version" '
    /^## / {
      if (found) exit
      h = $0
      sub(/^##[ \t]+\[?/, "", h)
      sub(/[] \t].*$/, "", h)
      if (h == v) { found = 1; next }
    }
    found { print }
  ' "$file"
}

# the text of the section without blank lines and sub-headings (### Added): empty means nothing was written
body=$(section | sed -e '/^[[:space:]]*$/d' -e '/^###/d')

case $cmd in
  check)
    if [ -n "$body" ]; then
      echo "ok: $file has an entry for $version"
    else
      case $version in
        *-*) echo "warning: $file has no entry for the prerelease $version" ;;
        *) echo "error: $file has no entry (or an empty one) for $version: add '## [$version]' with what changed" >&2; exit 1 ;;
      esac
    fi
    ;;
  notes)
    [ -z "$body" ] || section | sed -e :a -e '/^[[:space:]]*$/{$d;N;ba' -e '}' | sed '/./,$!d'
    ;;
  *) echo "usage: changelog.sh check|notes <version> [file]" >&2; exit 2 ;;
esac
