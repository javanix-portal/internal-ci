# CLAUDE.md

Shared CI of the `javanix-portal` repositories: reusable workflows (`.github/workflows`), scripts (`scripts/ci`, `scripts/new-repo.sh`), docs (`docs/`), file templates (`templates/release/`). Public on purpose (callers check out `scripts/ci` with the workflow token). Callers use `@v1`, a moving major tag: a change on `main` reaches nobody until `v1` is moved (`scripts/tag-release.sh <patch|minor|major> [-n]`: tags `vX.Y.Z` and moves `v1`; run it after `ci` of the merge is green). A breaking change of workflow inputs is `v2`.

## Releases (the Release button)

Read `docs/release.md` before touching or connecting anything. Rules:
- No version, no tag and no README example is edited by hand: `scripts/ci/release.py` (tests `release_test.py`) does it in the pull request that `release-prepare.yml` opens; merging it releases; `release-tag.yml` makes the tag from the merged state when the publish workflow starts on a tag.
- Notes go under `## [Unreleased]` of the component's changelog. An empty Unreleased makes the button fail on purpose.
- When asked to connect a repository, follow the checklist in `docs/release.md`: decide per component the `tag-prefix`, `changelog`, `version-files` (files whose number the build reads; `[]` when the version comes from the tag) and `readme-examples` (every README line that shows the latest version), write `.github/release.json` and `.github/workflows/release.yml` from `templates/release/`, add `## [Unreleased]`. Look at the repository's build and README first; never guess a file.
- The token is the organization's release GitHub App (variable `RELEASE_APP_ID`, secret `RELEASE_APP_PRIVATE_KEY`, installed on all repositories): nothing per repository. `GITHUB_TOKEN` cannot be used, it starts no workflow.
- On the button (since 2026-12-11): `shared-java-libs`, `shared-helm-charts`, `ui-widgets`, `service-idp`, `-skills`, `-pinmap`, `-rwx`. `infrastructure/scripts/release.sh` is deprecated; delete it (and its runbook parts) after the first app release through the button worked.
