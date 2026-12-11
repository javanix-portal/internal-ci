# Create a new repository

The baseline of every repository of the organization is the template repository
[`internal-template`](https://github.com/javanix-portal/internal-template) (marked "Template repository"): `.github/CODEOWNERS`,
`renovate.json` and `.github/workflows/gitleaks.yml`. The script creates a repository from it:

```bash
scripts/new-repo.sh <name> [--public] [--release <component>]     # private by default, needs an authenticated gh
```

Then:

1. **Dependency updates:** `renovate.json` is in the new repository (it extends the shared config of `internal-ci`) and the Renovate app covers all repositories: nothing to do. Details and what Renovate updates: [renovate.md](renovate.md).
2. **CODEOWNERS:** `* @davydov-vyacheslav` by default; use a team (`@javanix-portal/maintainers`) once there are more maintainers.
3. **gitleaks:** nothing to do. The workflow calls the reusable `gitleaks-scan.yml` of `internal-ci` (the check is named
   `gitleaks / scan`; the gitleaks version is bumped only there). A project-specific allowlist goes to `.gitleaks.toml` in the
   repository root (see `service-idp`). Do not copy the gitleaks step into other workflows.
4. **Branch protection** is the ruleset of `scripts/repo-settings.py` (`new-repo.sh` applies it with the profile `baseline`; docs/repo-settings.md). The required status checks must be the names that really arrive (`ci / backend`, `ci / frontend`, `ci / image`,
   `gitleaks / scan`...: the job name of the caller's workflow, then the job of the reusable one). A name from before a workflow was
   renamed waits forever ("Expected") and blocks every pull request, the release pull request included.
5. Check that the repository is covered by the organization rulesets (once they exist).

A repository created by hand: "Use this template" on the template repository's page, or copy its `.github`. Changing the
baseline: edit `internal-template` and the three files in the existing repositories (a template is copied once, there is no
automatic roll-out).
