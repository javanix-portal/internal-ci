# Contributor instructions

Entry point: [README](README.md). Read the relevant owner guide before changing CI behaviour:
[app CI](docs/app-ci.md), [releases](docs/release.md), [dependencies](docs/dependencies.md),
[repository settings](docs/repo-settings.md), [new repositories](docs/new-repository.md).

- Workflow consumers use a versioned major ref; main alone does not update callers. the `release-ci` workflow (Actions > release-ci; it runs scripts/tag-release.sh) publishes internal-ci's version/ref after CI passes.
- Keep workflow inputs backward-compatible within a major version and portal-ref aligned with the caller's uses ref.
- Release/version changes are made by release.py according to each repository's release.json; no hand-edited releases or tag workarounds.
- config/repo-settings.json is the source of truth for settings; do not change GitHub settings without the matching config change. Required checks must match names that actually run on every relevant PR.
- config/consumers.json contains external consumers only. Update dependency/audit detection together when adding a component or kind.
- Python scripts use the standard library and gh through subprocess; scripts that mutate state expose a preview/dry-run and have isolated unittest coverage.
- Use shell for thin command wrappers; validate with shellcheck/bash -n. Do not rewrite script languages without being asked. gh is the GitHub API client; jq is not assumed on macOS.
- Do not introduce a third-party dependency-update service without being asked.
- Packages publish on releases only. Preserve fork-safe token handling, no latest/edge image pushes and the configured provenance/SBOM policy.
- Shared application requirements live in [infrastructure](https://github.com/javanix-portal/infrastructure/blob/main/docs/README.md); fix a shared workflow here rather than copying it to apps.

Shared Claude roles: [product agents](https://github.com/javanix-portal/infrastructure/blob/main/docs/agents.md).
