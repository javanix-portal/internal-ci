# Dependency updates

Two mechanisms, each for what it can do:

1. **Dependabot** (`.github/dependabot.yml` in every repository) updates what comes from public registries: npm, Docker images, GitHub
   Actions, Gradle and Maven libraries of other people. Weekly, grouped, as before. Dependabot **alerts and security updates** are on
   (`config/repo-settings.json`).
2. **The release workflows of the producers** open a pull request in every repository that uses *our* components, right after a release:
   the Java libraries (identity, web, testkit), the library chart
   `portal-lib` and the npm package `@javanix-portal/widgets`.

## Why not Dependabot for our own components
Found in its logs on 2026-12-11 (Renovate would handle them, but we did not want a third-party service):
- `portal-lib` is an OCI chart: Dependabot reads Helm dependencies with `helm repo add`, which fails for `oci://`. It never bumps it.
- Our libraries are on a static Maven repository on GitHub Pages: Dependabot reads the metadata and recognizes `web 0.1.5`, but then reports an
  empty "latest version" for `identity` and `web` and opens nothing. A group `portal-libs` also lost to the more specific
  `backend-minor-and-patch` group.
- `@javanix-portal/widgets` is on GitHub Packages, which needs a token Dependabot does not have.
- A Helm `values.yaml` tag with a digest (`tag: 1.28-alpine@sha256:...`, the nginx of `service-pinmap`) makes its Helm updater fail.
So a consumer's `dependabot.yml` ignores `com.javanix.portal:*` and `@javanix-portal/widgets`, has no `helm` entry, and a registry
`portal-libs` (the Pages Maven repository with throw-away credentials from the organization Dependabot secret `PORTAL_LIBS_PASSWORD`),
because without it Dependabot fails the whole gradle update with "private package registry". The nginx digest of pinmap is bumped by hand.

## The fan-out after a release
The last job of the publish workflow of `shared-java-libs`, `shared-helm-charts` and `ui-widgets` is `bump-consumers`
(`.github/workflows/bump-consumers.yml`, `scripts/bump-consumers.py`):
- reads `config/consumers.json` (component → the repositories and the file that has its version);
- for each: clones it, changes the version (a key of `libs.versions.toml`; the `portal-lib` dependency in `Chart.yaml` followed by
  `helm dependency update`, which rewrites `Chart.lock`; `package.json` followed by `npm install --package-lock-only`), commits on
  `deps/<component>-<version>` and opens a pull request `build(deps): <component> <version>`;
- skips a repository that is on that version or a newer one, or that has the branch (a second run is harmless); a prerelease is ignored;
- when it fails in a repository it opens an issue there with the error and goes on with the others.
The pull request is made with the token of the release GitHub App (so that the checks run on it). For the widgets, npm has to read the
package on GitHub Packages: the called workflow runs with the `GITHUB_TOKEN` of `ui-widgets` (the caller must allow `packages: read`), which may read
the package it owns (no personal token). A failed run is repeated with Actions > `bump-widgets` in `ui-widgets`.
You review the changelog of the release, let the checks run and merge.

A release that was not offered (a repository added to the config later, a failed run) is caught up by hand: Actions >
`bump-consumers-manual` > Run workflow (component and version; for `widgets`: Actions > `bump-widgets` in `ui-widgets`, which has the token that may read its package).
The App needs the permissions Contents, Pull requests and **Issues** (read and write); without Issues the token step fails with "The
permissions requested are not granted to this installation" (also in the weekly audit).

## Keeping the list of consumers right
`config/consumers.json` is written by hand, so a new app that uses a shared component must be added to it, or it silently gets no updates.
Three safety nets:
- **Weekly audit** (`consumers-audit.yml`, `scripts/consumers-audit.py`): scans every repository of the organization for a Gradle catalog using
  `com.javanix.portal:identity|web|testkit`, a `Chart.yaml` depending on `portal-lib`
  and a `package.json` depending on `@javanix-portal/widgets`, and compares with the config. A difference opens (or updates) the issue **`consumers.json is out of date`** in
  `internal-ci` and closes it when the config is right again. It also runs on every push that changes the config.
- **The checklist of a new repository** (`docs/new-repository.md`, the `CLAUDE.md` of the template): "uses a shared component? add it to
  `consumers.json`".
- **`new-repo.sh`** reminds you at the end.

## When you add a repository or a component
- A repository that uses a component: add `{"repo": ..., "file"|"dir": ...}` to that component's `consumers` in `config/consumers.json`,
  merge, done. Its `dependabot.yml` needs the registry and the `ignore` entries above (the template's file explains).
- A new shared component: a new entry in `components` (`kind`: `catalog` with `key`, `helm` with `chart`, `npm` with `package`; a new kind
  needs code in `bump-consumers.py`, with a test), the `bump-consumers` job in the producer's publish workflow, and the detection rule in
  `consumers-audit.py`.
- Tests: `python3 -m unittest scripts/ci/bump_consumers_test.py scripts/ci/consumers_audit_test.py`.

The registry lists external repository consumers only; do not register a producer as its own consumer.
