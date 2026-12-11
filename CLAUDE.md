# CLAUDE.md

Shared CI of the `javanix-portal` repositories: reusable workflows (`.github/workflows`), scripts (`scripts/ci`, `scripts/new-repo.sh`), docs (`docs/`), file templates (`templates/release/`). Public on purpose (callers check out `scripts/ci` with the workflow token). Callers use `@v1`, a moving major tag: a change on `main` reaches nobody until `v1` is moved (`scripts/tag-release.sh <patch|minor|major> [-n]`: tags `vX.Y.Z` and moves `v1`; run it after `ci` of the merge is green). A breaking change of workflow inputs is `v2`.

## Releases (the Release button)

Read `docs/release.md` before touching or connecting anything. Rules:
- No version, no tag and no README example is edited by hand: `scripts/ci/release.py` (tests `release_test.py`) does it in the pull request that `release-prepare.yml` opens; merging it releases; `release-tag.yml` makes the tag from the merged state when the publish workflow starts on a tag.
- Notes go under `## [Unreleased]` of the component's changelog. An empty or missing Unreleased still releases, with an entry that says no changes were recorded.
- When asked to connect a repository, follow the checklist in `docs/release.md`: decide per component the `tag-prefix`, `changelog`, `version-files` (files whose number the build reads; `[]` when the version comes from the tag) and `readme-examples` (every README line that shows the latest version), write `.github/release.json` and `.github/workflows/release.yml` from `templates/release/`, add `## [Unreleased]`. Look at the repository's build and README first; never guess a file.
- The token is the organization's release GitHub App (variable `RELEASE_APP_ID`, secret `RELEASE_APP_PRIVATE_KEY`, installed on all repositories): nothing per repository for a public one; a PRIVATE repository on the free plan gets no organization variables or secrets, so `RELEASE_APP_ID` and `RELEASE_APP_PRIVATE_KEY` must be set on the repository itself (`docs/release.md`). `GITHUB_TOKEN` cannot be used, it starts no workflow.
- On the button (since 2026-12-11): `shared-java-libs`, `shared-helm-charts`, `ui-widgets`, `service-idp`, `-skills`, `-pinmap`, `-rwx`. The old `infrastructure/scripts/release.sh` is deleted.

## Dependabot (every repository)

Dependabot is how the apps get new versions of the portal's libraries and of `portal-lib`; nothing here pushes bumps to consumers. Rules (template: `../internal-template/.github/dependabot.yml`):
- A Gradle app that uses `com.javanix.portal:*` needs the `portal-libs` registry (Maven repository on Pages, throw-away credentials from the organization Dependabot secret `PORTAL_LIBS_PASSWORD`) and the group `portal-libs` (`com.javanix.portal*`, first in the list). Without the registry the whole gradle update fails with "private package registry".
- An app whose chart depends on `portal-lib` needs the `helm` ecosystem on `/deploy/chart`; an image with a digest in `tag:` of `values.yaml` goes under `ignore` (the helm updater fails on it) and is bumped by hand.
- `@javanix-portal/widgets` stays under `ignore` in the npm entry (GitHub Packages needs a token).
- After changing a `dependabot.yml`, use "Check for updates" and read the run; the required status checks of the branch protection must use the names that really arrive (`ci / backend`...), or every pull request waits forever.
