# Dependency updates: Renovate

Renovate (the hosted Mend Renovate GitHub App, free for public repositories) opens the pull requests that update dependencies in every
`javanix-portal` repository. It replaces Dependabot **version updates** (Dependabot could not read an OCI Helm chart and left our own
libraries unresolved, see below). Dependabot **alerts and security updates** stay on (`config/repo-settings.json`): they need no file.

## How it is set up
- **The shared config** is `default.json` at the root of this repository (a Renovate preset: `internal-ci` is public). Every repository has a
  `renovate.json` that only extends it, and nothing else:
  ```json
  {"$schema": "https://docs.renovatebot.com/renovate-schema.json", "extends": ["github>javanix-portal/internal-ci"]}
  ```
  Change a rule in `default.json`, merge to `main`: every repository gets it on its next run. There is no `@v1` for this preset: it is read
  from the default branch, so a mistake in it reaches everybody. Check a change with
  `npx --yes --package renovate -- renovate-config-validator default.json`.
- **What it updates** (it finds each by itself): Gradle (`libs.versions.toml`, plugins, wrapper), Maven (`service-idp`), npm, Dockerfiles, image
  tags in `values.yaml` (also `tag: 1.28-alpine@sha256:...`: the tag and the digest are bumped together), Helm chart dependencies
  (`Chart.yaml`, **OCI included**: `portal-lib`), GitHub Actions (pinned to a digest with the version in a comment).
- **When and how many:** Mondays before 06:00 UTC, at most 6 open pull requests. Titles start with `build(deps):` (squash merge uses the title).
  The **Dependency Dashboard** (an issue in each repository, `Dependency Dashboard`) lists everything pending and lets you trigger a PR by
  ticking a box, even outside the schedule: that is the "Check for updates" button of Renovate.
- **Groups** (rules at the end win): `github actions`, `container images`, `npm minor and patch`, `backend minor and patch` (Gradle, Maven),
  `spring` (Boot and Modulith move together), `portal libs` (identity, web, testkit: one pull request), `portal-lib chart` (its own pull
  request). A major update is always a pull request of its own.
- **Our libraries:** `com.javanix.portal:**` is looked up in `https://javanix-portal.github.io/shared-java-libs/maven` (public, no credentials).
- **Switched off on purpose:** `@javanix-portal/widgets` (GitHub Packages needs a token Renovate does not have: bump it by hand, `TODO.md`)
  and `javanix-portal/internal-ci` (our reusable workflows are called on the moving tag `@v1`; they must never be pinned or bumped).

## Setup (once per organization)
1. Install the app: https://github.com/apps/renovate > Install > `javanix-portal` > **All repositories**. Hosted Renovate then runs on its own
   schedule; there is nothing to host and no secret to store.
2. The repositories already contain `renovate.json`, so no "Configure Renovate" onboarding pull request is made. The first run opens the
   pending updates (many at once, since nothing was bumped by the old Dependabot setup for a while: merge them in groups) and creates the
   Dependency Dashboard issue.
3. Delete what is no longer used: the organization Dependabot secret `PORTAL_LIBS_PASSWORD` (it fed a throw-away credential to a Dependabot
   registry), and in each repository the file `.github/dependabot.yml` (already removed in the files).

## A new repository
It gets `renovate.json` from `internal-template`; the app (all repositories) covers it. Nothing else to do. The first pull request needs the
required checks of its profile (`docs/repo-settings.md`), like every other one.

## Reading what Renovate did
- The Dependency Dashboard issue of the repository: detected files, open and rate-limited updates, errors.
- The app's logs per repository: https://developer.mend.io/github/javanix-portal/<repository> (needs a login with GitHub).
- A pull request that is not what you want: close it with a comment; Renovate will not reopen the same version. To stop a dependency for
  good, add a rule to `default.json` (`enabled: false`), not to a single repository, unless it is specific to it.

## Why not Dependabot
On 2026-12-11 the logs of Dependabot showed: Helm dependencies are read with `helm repo add`, which fails for `oci://` (so `portal-lib` was never
bumped); Gradle read our Pages repository and listed `web 0.1.5` but then reported an empty "latest version" and opened nothing; a group
that is "more specific" took our libraries from the `portal-libs` group; and a tag with a digest (`tag: 1.28@sha256:...`) made the Helm updater
fail. Renovate handles all four.
