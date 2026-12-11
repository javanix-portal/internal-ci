#!/usr/bin/env bash
# Create a repository of the organization from the template repository javanix-portal/internal-template (CODEOWNERS,
# Dependabot, the gitleaks workflow). Needs an authenticated gh; the template repository must be marked as a template.
#   scripts/new-repo.sh <name> [--public]       private by default
set -euo pipefail
NAME=${1:?usage: new-repo.sh <name> [--public]}
VIS=${2:---private}
gh repo create "javanix-portal/$NAME" "$VIS" --template javanix-portal/internal-template --include-all-branches=false
echo "created https://github.com/javanix-portal/$NAME; add the project's ecosystems to .github/dependabot.yml"
echo "releases: the organization GitHub App covers it; to use the Release button follow the checklist in internal-ci/docs/release.md"
