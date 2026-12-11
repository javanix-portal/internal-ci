#!/usr/bin/env bash
# Create a repository of the organization from the template repository javanix-portal/internal-template (CODEOWNERS,
# Dependabot, the gitleaks workflow, CLAUDE.md). Needs an authenticated gh; the template repository must be marked as a template.
#   scripts/new-repo.sh <name> [--public] [--release <component>]       private by default
#
# --release <component>   also connects the repository to the Release button (internal-ci/docs/release.md): writes
#                         .github/release.json and .github/workflows/release.yml from templates/release/ for one component
#                         (tag prefix `v`, changelog CHANGELOG.md) and a CHANGELOG.md with an empty `## [Unreleased]`, then pushes.
#                         Right for a repository whose publish workflow starts on a tag (apps, libraries). Others: see the checklist.
set -euo pipefail

usage() { echo "usage: new-repo.sh <name> [--public] [--release <component>]" >&2; exit 2; }
NAME=${1:-}; [[ -n "$NAME" && "$NAME" != --* ]] || usage
shift
VIS=--private; COMPONENT=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --public) VIS=--public ;;
    --private) VIS=--private ;;
    --release) COMPONENT=${2:-}; [[ -n "$COMPONENT" ]] || usage; shift ;;
    *) usage ;;
  esac
  shift
done

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
gh repo create "javanix-portal/$NAME" "$VIS" --template javanix-portal/internal-template --include-all-branches=false
echo "created https://github.com/javanix-portal/$NAME"

if [[ -n "$COMPONENT" ]]; then
  WORK="$(mktemp -d)"
  # the template is copied by GitHub in the background: wait until the clone has the baseline
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    rm -rf "$WORK/$NAME"
    if gh repo clone "javanix-portal/$NAME" "$WORK/$NAME" -- --quiet 2>/dev/null && [[ -d "$WORK/$NAME/.github" ]]; then break; fi
    sleep 3
  done
  [[ -d "$WORK/$NAME/.github" ]] || { echo "error: the new repository is not ready, add the Release button by hand (docs/release.md)" >&2; exit 1; }
  cd "$WORK/$NAME"
  sed "s/NAME/$COMPONENT/g" "$HERE/templates/release/release.json" > .github/release.json
  sed "s/NAME/$COMPONENT/g" "$HERE/templates/release/release.yml" > .github/workflows/release.yml
  [[ -f CHANGELOG.md ]] || printf '# Changelog\n\nThe version of a release is its git tag, made when the pull request of the Release button (Actions > release) is merged; write the notes under `## [Unreleased]`.\n\n## [Unreleased]\n' > CHANGELOG.md
  git add -A
  git commit --quiet -m "ci: connect to the Release button ($COMPONENT)"
  git push --quiet origin HEAD
  echo "release button: connected (component $COMPONENT); the first release needs no tag: 0.0.0 -> 0.1.0 with minor"
  echo "clone: $WORK/$NAME"
fi

echo "next: add the project's ecosystems to .github/dependabot.yml, set the required status checks of the branch protection, see internal-ci/docs/new-repository.md"
