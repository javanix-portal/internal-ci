#!/usr/bin/env bash
# End-to-end check of the new-repository path on a throw-away PUBLIC repository (needs an authenticated gh):
#   1. new-repo.sh <name> --public --release test   (template + Release button files)
#   2. the workflows `release` and `gitleaks` of the first push are green (the GitHub App token step works)
#   3. the Release button (workflow_dispatch, minor) opens the pull request release/test-0.1.0 with the entry [0.1.0]
#   4. the pull request is merged and the tag v0.1.0 appears (release-tag from the merged state)
#   5. the repository is deleted (needs the delete_repo scope: `gh auth refresh -s delete_repo`), unless --keep
#
#   scripts/smoke-new-repo.sh [name] [--keep]       name defaults to smoke-<timestamp>
# Exit code 0 only when every step passed. A public repository gets the organization's variable and secret, so this also proves them.
set -euo pipefail

NAME=""; KEEP=0
for a in "$@"; do
  case "$a" in
    --keep) KEEP=1 ;;
    -*) echo "usage: smoke-new-repo.sh [name] [--keep]" >&2; exit 2 ;;
    *) NAME=$a ;;
  esac
done
NAME=${NAME:-smoke-$(date +%s)}
R="javanix-portal/$NAME"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fail() { echo "FAIL: $*" >&2; echo "repository kept for inspection: https://github.com/$R" >&2; exit 1; }
ok() { echo "ok:   $*"; }

# wait_run <workflow file> [event]: the newest run of the workflow completes with success (up to 5 minutes)
wait_run() {
  local wf=$1 i out
  for i in $(seq 1 60); do
    out=$(gh run list --repo "$R" --workflow "$wf" --limit 1 --json status,conclusion --jq '.[0] | "\(.status) \(.conclusion)"' 2>/dev/null || true)
    case "$out" in
      "completed success") return 0 ;;
      completed*) fail "$wf finished with: $out (open https://github.com/$R/actions)" ;;
    esac
    sleep 5
  done
  fail "$wf did not finish in time"
}

"$HERE/new-repo.sh" "$NAME" --public --release test
ok "repository created: https://github.com/$R"

for f in .github/release.json .github/workflows/release.yml .github/workflows/gitleaks.yml .github/dependabot.yml .github/CODEOWNERS CLAUDE.md CHANGELOG.md; do
  gh api "repos/$R/contents/$f" --silent 2>/dev/null || fail "missing file $f in the new repository"
done
ok "baseline and Release button files are there"

gh api "repos/$R/rulesets" --jq '.[].name' | grep -qx 'main protection' || fail "the ruleset 'main protection' was not applied (scripts/repo-settings.py)"
gh api "repos/$R" --jq '.allow_squash_merge and (.allow_merge_commit|not) and .delete_branch_on_merge' | grep -qx true || fail "the merge settings were not applied"
ok "organization settings applied (ruleset, squash only, delete branch on merge)"

wait_run release.yml
ok "release (push to main): green, so the App token step works with the organization's variable and secret"
wait_run gitleaks.yml
ok "gitleaks: green"

gh workflow run release.yml --repo "$R" -f component=test -f bump=minor
sleep 10
PR=""
for _ in $(seq 1 30); do
  PR=$(gh pr list --repo "$R" --head release/test-0.1.0 --json number --jq '.[0].number' 2>/dev/null || true)
  [[ -n "$PR" ]] && break
  sleep 5
done
[[ -n "$PR" ]] || fail "the Release button did not open the pull request release/test-0.1.0"
ok "pull request #$PR opened"

gh api "repos/$R/pulls/$PR/files" --jq '.[].filename' | grep -qx CHANGELOG.md || fail "the pull request does not change CHANGELOG.md"
gh api "repos/$R/contents/CHANGELOG.md?ref=release/test-0.1.0" --jq .content | base64 --decode | grep -q '^## \[0.1.0\]' || fail "CHANGELOG.md of the pull request has no [0.1.0] entry"
ok "the pull request carries the entry [0.1.0]"

gh pr merge "$PR" --repo "$R" --squash --admin --delete-branch 2>/dev/null || gh pr merge "$PR" --repo "$R" --squash --delete-branch || fail "could not merge the pull request"
ok "pull request merged"

for _ in $(seq 1 60); do
  gh api "repos/$R/git/ref/tags/v0.1.0" --silent 2>/dev/null && break
  sleep 5
done
gh api "repos/$R/git/ref/tags/v0.1.0" --silent 2>/dev/null || fail "the tag v0.1.0 did not appear after the merge"
ok "tag v0.1.0 made from the merged state"

echo "ALL OK"
if [[ $KEEP -eq 0 ]]; then
  gh repo delete "$R" --yes && echo "deleted $R" || echo "could not delete $R (gh auth refresh -s delete_repo); delete it by hand"
fi
