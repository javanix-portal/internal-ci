# Create a new repository

The baseline of every repository of the organization is the template repository
[`internal-template`](https://github.com/javanix-portal/internal-template) (marked "Template repository"): `.github/CODEOWNERS`,
`.github/dependabot.yml` and `.github/workflows/gitleaks.yml`. The script creates a repository from it:

```bash
scripts/new-repo.sh <name> [--public]     # private by default, needs an authenticated gh
```

Then:

1. **Dependabot:** add the ecosystems the project uses to `.github/dependabot.yml` (maven, gradle, npm, docker; one entry
   per directory with a manifest). Group updates, as in `service-pinmap/.github/dependabot.yml`.
   A Gradle app that uses `com.javanix.portal:*` also needs the `portal-libs` registry block (commented in the template; the
   password is the organization's Dependabot secret `PORTAL_LIBS_PASSWORD`, shared with the repositories it is granted to:
   add the new repository to that secret in the organization settings).
2. **CODEOWNERS:** `* @davydov-vyacheslav` by default; use a team (`@javanix-portal/maintainers`) once there are more maintainers.
3. **gitleaks:** nothing to do. The workflow calls the reusable `gitleaks-scan.yml` of `internal-ci` (the check is named
   `gitleaks / scan`; the gitleaks version is bumped only there). A project-specific allowlist goes to `.gitleaks.toml` in the
   repository root (see `service-idp`). Do not copy the gitleaks step into other workflows.
4. Check that the repository is covered by the organization rulesets (once they exist).

A repository created by hand: "Use this template" on the template repository's page, or copy its `.github`. Changing the
baseline: edit `internal-template` and the three files in the existing repositories (a template is copied once, there is no
automatic roll-out).
