#!/usr/bin/env bash
# Create a repository of the organization from the template repository javanix-portal/internal-template (CODEOWNERS,
# Dependabot, the gitleaks workflow, CLAUDE.md). Needs an authenticated gh; the template repository must be marked as a template.
#   scripts/new-repo.sh <name> [--public] [--release <component>] [--profile <profile>]       private by default
#
# --release <component>   also connects the repository to the Release button (internal-ci/docs/release.md): writes
#                         .github/release.json and .github/workflows/release.yml from templates/release/ for one component
#                         (tag prefix `v`, changelog CHANGELOG.md) and a CHANGELOG.md with an empty `## [Unreleased]`, then pushes.
#                         Right for a repository whose publish workflow starts on a tag (apps, libraries). Others: see the checklist.
#
# --profile <profile>     the set of required status checks of the branch ruleset (config/repo-settings.json, default `baseline`: only the gitleaks check);
#                         the other settings of the organization (squash merge, rulesets, security) are applied by repo-settings.py at the end.
#
# A PRIVATE repository does not get the organization's variables and secrets on the free plan, so the release GitHub App
# (RELEASE_APP_ID, RELEASE_APP_PRIVATE_KEY) must be set on the repository itself. Export RELEASE_APP_ID and RELEASE_APP_KEY_FILE
# (the path of the App's .pem) and this script does it; otherwise it only warns. Public repositories need nothing.
set -euo pipefail

usage() { echo "usage: new-repo.sh <name> [--public] [--release <component>] [--profile <profile>]" >&2; exit 2; }
NAME=${1:-}; [[ -n "$NAME" && "$NAME" != --* ]] || usage
shift
VIS=--private; COMPONENT=""; PROFILE=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --public) VIS=--public ;;
    --private) VIS=--private ;;
    --release) COMPONENT=${2:-}; [[ -n "$COMPONENT" ]] || usage; shift ;;
    --profile) PROFILE=${2:-}; [[ -n "$PROFILE" ]] || usage; shift ;;
    *) usage ;;
  esac
  shift
done

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
gh repo create "javanix-portal/$NAME" "$VIS" --template javanix-portal/internal-template --include-all-branches=false
echo "created https://github.com/javanix-portal/$NAME"

if [[ "$VIS" == --private ]]; then
  if [[ -n "${RELEASE_APP_ID:-}" && -f "${RELEASE_APP_KEY_FILE:-}" ]]; then
    gh variable set RELEASE_APP_ID --repo "javanix-portal/$NAME" --body "$RELEASE_APP_ID"
    gh secret set RELEASE_APP_PRIVATE_KEY --repo "javanix-portal/$NAME" < "$RELEASE_APP_KEY_FILE"
    echo "private repository: RELEASE_APP_ID and RELEASE_APP_PRIVATE_KEY set on the repository"
  else
    echo "warning: private repository: the organization's RELEASE_APP_ID / RELEASE_APP_PRIVATE_KEY do not reach it (free plan); set them on the repository (docs/release.md) or export RELEASE_APP_ID and RELEASE_APP_KEY_FILE and run again" >&2
  fi
fi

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

# last: the rulesets would ask for a pull request for the pushes above
python3 "$HERE/scripts/repo-settings.py" "$NAME" ${PROFILE:+--profile "$PROFILE"} || echo "warning: some organization settings failed (see above); rerun scripts/repo-settings.py $NAME" >&2

echo "next: add the project's ecosystems to .github/dependabot.yml; if it uses com.javanix.portal:*, portal-lib or @javanix-portal/widgets, add it to internal-ci/config/consumers.json (otherwise it gets no update pull requests); set the profile and the required status checks when the workflows exist; see internal-ci/docs/new-repository.md"
