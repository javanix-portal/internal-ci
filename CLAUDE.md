# CLAUDE.md

Shared CI of the `javanix-portal` repositories: reusable workflows (`.github/workflows`), scripts (`scripts/ci`, `scripts/new-repo.sh`), docs (`docs/`), file templates (`templates/release/`). Public on purpose (callers check out `scripts/ci` with the workflow token). Callers use `@v1`, a moving major tag: a change on `main` reaches nobody until `v1` is moved (`scripts/tag-release.sh <patch|minor|major> [-n]`: tags `vX.Y.Z` and moves `v1`; run it after `ci` of the merge is green). A breaking change of workflow inputs is `v2`.

## Releases (the Release button)

Read `docs/release.md` before touching or connecting anything. Rules:
- No version, no tag and no README example is edited by hand: `scripts/ci/release.py` (tests `release_test.py`) does it in the pull request that `release-prepare.yml` opens; merging it releases; `release-tag.yml` makes the tag from the merged state when the publish workflow starts on a tag.
- Notes go under `## [Unreleased]` of the component's changelog. An empty or missing Unreleased still releases, with an entry that says no changes were recorded.
- When asked to connect a repository, follow the checklist in `docs/release.md`: decide per component the `tag-prefix`, `changelog`, `version-files` (files whose number the build reads; `[]` when the version comes from the tag) and `readme-examples` (every README line that shows the latest version), write `.github/release.json` and `.github/workflows/release.yml` from `templates/release/`, add `## [Unreleased]`. Look at the repository's build and README first; never guess a file.
- The token is the organization's release GitHub App (variable `RELEASE_APP_ID`, secret `RELEASE_APP_PRIVATE_KEY`, installed on all repositories): nothing per repository for a public one; a PRIVATE repository on the free plan gets no organization variables or secrets, so `RELEASE_APP_ID` and `RELEASE_APP_PRIVATE_KEY` must be set on the repository itself (`docs/release.md`). `GITHUB_TOKEN` cannot be used, it starts no workflow.
- On the button (since 2026-12-11): `shared-java-libs`, `shared-helm-charts`, `ui-widgets`, `service-idp`, `-skills`, `-pinmap`, `-rwx`. The old `infrastructure/scripts/release.sh` is deleted.

## Dependency updates (Dependabot + the fan-out of the release workflows, every repository)

Read `docs/dependencies.md`. Third-party dependencies: Dependabot (`.github/dependabot.yml`). Our own components (identity, web, testkit, `portal-lib`, `@javanix-portal/widgets`): the producer's publish workflow ends with `bump-consumers`, which opens a pull request in each repository listed in `config/consumers.json` (Dependabot cannot read an OCI chart, returned an empty latest version for our libraries and has no token for GitHub Packages). Rules for me:
- **A repository that uses a shared component must be in `config/consumers.json`.** When I create or connect a repository, or add a dependency on a component, I add it there (and check `dependabot.yml` has the registry and the `ignore` entries), in the same change. A weekly audit (`consumers-audit.yml`) opens the issue "consumers.json is out of date" in `internal-ci` when I forget: read that issue when it exists.
- A Gradle app using `com.javanix.portal:*` needs the `portal-libs` registry in `dependabot.yml` (Pages Maven repository, throw-away credentials from the org Dependabot secret `PORTAL_LIBS_PASSWORD`, otherwise the whole gradle update fails) and `ignore: com.javanix.portal:*`. No `helm` entry for `portal-lib`, `@javanix-portal/widgets` under `ignore`.
- The release App needs Contents, Pull requests and Issues (read and write): `bump-consumers.yml` and `consumers-audit.yml` ask for them. A catch-up of a missed release: Actions > `bump-consumers-manual`.
- A new shared component or a new kind of consumer needs code and a test in `bump-consumers.py` and a rule in `consumers-audit.py`.
- Renovate was tried and dropped (2026-12-11, no third-party service); do not reintroduce it without being asked.
- The required status checks of the branch protection must use the names that really arrive (`ci / backend`...), or every update pull request waits forever.

## Repository settings

Read `docs/repo-settings.md`. The rules (squash only, the commit is the PR title with no body, delete branch on merge, ruleset "main protection" with a code-owner review and the required checks of the profile, ruleset "tag protection", private vulnerability reporting, Dependabot alerts, secret scanning, read-only token) are code: `config/repo-settings.json` + `scripts/repo-settings.py`; `new-repo.sh` runs it last. Rules for me:
- Never change a repository's settings by hand-made API calls or advice to click in the UI without also changing the config; the config is the source of truth.
- A new repository starts on profile `baseline` (gitleaks only); when it gets workflows, add its profile and its real check names (from a recent pull request) to the config. A required check that does not run on every pull request blocks them all.
- Open items are in `TODO.md` (direct pushes to `main` are still allowed on purpose).

## Which language for a script (decided 2026-12-11)

- **Python 3, standard library only** (plus `gh` called through `subprocess`, never a pip package) for a script that builds or reads JSON, or has conditions beyond a few lines: `scripts/ci/release.py`, `scripts/repo-settings.py`. It gets unit tests (`unittest`, no network: the `gh` call is replaced in tests) that run in `ci.yml`, and a `--dry-run` when it changes something.
- **POSIX `sh` or `bash`** for a thin wrapper around commands (git, gh, docker, helm): `scripts/new-repo.sh`, `tag-release.sh`, `smoke-new-repo.sh`, `scripts/ci/*.sh`. Shellchecked (`ci.yml`), `bash -n` at least.
- `gh` is the HTTP client for the GitHub API (`gh api`); do not hand-write curl with tokens. `jq` is not assumed to be installed (it is not on macOS by default).
- Do not rewrite one into the other without being asked.

## Packages (GHCR)

Only a release tag pushes an image (`app-ci.yml`, `service-idp/ci.yml`): `main` builds and smoke-tests it, a pull request only when the Dockerfile or the dependencies changed (`image-paths` in `app-ci.yml`), no package, no `edge`, no `sha-<7>`. Charts, widgets and libraries were already release-only. Never add a push on `main` back to clean up after it later. Release images are built with `provenance: false` and `sbom: false` (an attestation adds two untagged versions to every release in GHCR) and `flavor: latest=false` (the metadata action adds `latest` otherwise). Old leftovers: `scripts/packages-cleanup.py` (plan by default, `--delete` to delete; keeps release tags and the manifests they refer to; needs `read:packages`, `delete:packages`).
