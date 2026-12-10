#!/bin/sh
# Run: sh scripts/ci/changelog-test.sh
set -eu
script=$(cd "$(dirname "$0")" && pwd)/changelog.sh
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
cat > "$dir/CHANGELOG.md" <<'MD'
# Changelog

## [Unreleased]

## [1.2.0] - 2026-12-01

### Added
- one thing

### Fixed
- another

## [1.1.0]

## [1.0.0]
- first
MD

ok() {
  if sh "$script" "$@" >/dev/null 2>&1; then echo "ok: $*"; else echo "FAIL (should pass): $*" >&2; exit 1; fi
}
fail() {
  if sh "$script" "$@" >/dev/null 2>&1; then echo "FAIL (should fail): $*" >&2; exit 1; else echo "ok (fails): $*"; fi
}

ok check 1.2.0 "$dir/CHANGELOG.md"
ok check 1.0.0 "$dir/CHANGELOG.md"
fail check 1.1.0 "$dir/CHANGELOG.md"      # heading without text
fail check 1.3.0 "$dir/CHANGELOG.md"      # no heading
fail check 1.2 "$dir/CHANGELOG.md"        # a prefix is not the version
fail check 1.2.0 "$dir/missing.md"
ok check 2.0.0-rc.1 "$dir/CHANGELOG.md"   # a prerelease only warns

notes=$(sh "$script" notes 1.2.0 "$dir/CHANGELOG.md")
case $notes in "### Added
- one thing

### Fixed
- another") echo "ok: notes of 1.2.0" ;; *) echo "FAIL: notes were: $notes" >&2; exit 1 ;; esac
[ -z "$(sh "$script" notes 9.9.9 "$dir/CHANGELOG.md")" ] && echo "ok: no notes for an unknown version"
