# internal-ci

The shared CI of the portal repositories (`javanix-portal/*`): reusable GitHub Actions workflows, the scripts they use, and the
tool that creates a new repository. Public on purpose: other repositories check out `scripts/ci/` with the workflow token,
which cannot read a private repository.

| Path | Purpose |
|---|---|
| `.github/workflows/app-ci.yml` | the whole pipeline of a portal app (backend, frontend, image, smoke, chart). Guide: [docs/app-ci.md](docs/app-ci.md) |
| `.github/workflows/chart-static.yml` | static checks of a Helm chart (lint, render, kubeconform, forbidden kinds) |
| `.github/workflows/release-guard.yml`, `github-release.yml` | the gates of a release tag and the GitHub Release from the changelog |
| `.github/workflows/readme-version.yml` | after a release, a pull request that sets the version in the README example ([release runbook](https://github.com/javanix-portal/infrastructure/blob/main/docs/runbooks/release.md)) |
| `.github/workflows/gitleaks-scan.yml` | the one gitleaks job; the gitleaks version is bumped only here |
| `scripts/ci/` | `version.sh`, `changelog.sh`, `image-smoke.sh`, `chart-static.sh`, `sync-readme-version.sh` (with tests) |
| `scripts/new-repo.sh` | create a repository from [`internal-template`](https://github.com/javanix-portal/internal-template) ([docs/new-repository.md](docs/new-repository.md)) |

Callers use `uses: javanix-portal/internal-ci/.github/workflows/<name>.yml@main`; keep `portal-ref` equal to the ref of the `uses`
line. Tag `v1` and move to `@v1` once other people depend on it (see the guide).

Local use: check this repository out next to the others (`../internal-ci`); `infrastructure/scripts/release.sh` and the apps'
chart checks read the scripts from there.

Tests: `sh scripts/ci/version-test.sh`, `changelog-test.sh`, `sync-readme-version-test.sh`.

License: GNU Affero General Public License v3.0 or later, see [LICENSE](LICENSE).
