#!/usr/bin/env bash
# Tags a release of internal-ci and moves the major tag the callers use (`@v1`).
#
#   scripts/tag-release.sh <patch|minor|major|X.Y.Z> [-n] [-y]
#
# Makes the annotated tag vX.Y.Z on HEAD and (re)points vMAJOR at the same commit, then pushes both (the major tag with
# --force: it moves on every compatible release). A new major (v2) is made with `major` or an explicit 2.0.0 and does not touch v1.
# Refuses unless the checkout is on main, clean and equal to origin/main. The latest vX.Y.Z tag is the current version.
#   -n   dry run: print the plan, change nothing        -y   do not ask for confirmation
set -euo pipefail

die() { echo "error: $*" >&2; exit 1; }

dry=0; yes=0; args=()
for a in "$@"; do
  case "$a" in
    -n|--dry-run) dry=1 ;;
    -y|--yes) yes=1 ;;
    -h|--help) sed -n '2,/^set -euo/p' "$0" | sed '$d' | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) args+=("$a") ;;
  esac
done
[[ ${#args[@]} -eq 1 ]] || die "usage: tag-release.sh <patch|minor|major|X.Y.Z> [-n] [-y]"
what=${args[0]}

cd "$(dirname "${BASH_SOURCE[0]}")/.."
[[ "$(git branch --show-current)" == main ]] || die "not on main"
[[ -z "$(git status --porcelain)" ]] || die "uncommitted changes"
git fetch --quiet origin main --tags --force
[[ "$(git rev-parse HEAD)" == "$(git rev-parse origin/main)" ]] || die "main differs from origin/main (push or pull first)"

current=$(git tag -l 'v[0-9]*.[0-9]*.[0-9]*' | sed 's/^v//' | grep -E '^[0-9]+\.[0-9]+\.[0-9]+$' | sort -t. -k1,1n -k2,2n -k3,3n | tail -1 || true)
current=${current:-0.0.0}
IFS=. read -r ma mi pa <<<"$current"
case "$what" in
  major) next="$((ma + 1)).0.0" ;;
  minor) next="$ma.$((mi + 1)).0" ;;
  patch) next="$ma.$mi.$((pa + 1))" ;;
  *) [[ "$what" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "'$what' is not patch, minor, major or X.Y.Z"; next=$what ;;
esac
major=${next%%.*}
tag="v$next"
[[ -z "$(git tag -l "$tag")" ]] || die "tag $tag already exists locally"
[[ -z "$(git ls-remote --tags origin "refs/tags/$tag")" ]] || die "tag $tag already exists on origin"

echo "version:  $current -> $next"
echo "commit:   $(git rev-parse --short HEAD) ($(git log -1 --format=%s | cut -c1-60))"
echo "action:   tag $tag and move v$major to it, push both (callers on @v$major get this commit)"
[[ $dry -eq 1 ]] && { echo "(dry run: nothing changed)"; exit 0; }
if [[ $yes -ne 1 ]]; then
  read -r -p "Proceed? [y/N] " answer
  [[ "$answer" == y || "$answer" == Y ]] || die "aborted"
fi

git tag -a "$tag" -m "internal-ci $next"
git tag -f -a "v$major" -m "internal-ci v$major" "$tag^{}"
git push origin "$tag"
git push origin "v$major" --force
echo "done: $tag, v$major -> $(git rev-parse --short HEAD)"
