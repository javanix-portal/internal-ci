# Repository settings of the organization

The rules every `javanix-portal` repository follows are code: `config/repo-settings.json` (what), `scripts/repo-settings.py` (how, idempotent),
`scripts/ci/repo_settings_test.py` (tests). Organization rulesets are not used (not available on the free plan); the script applies the same
rules to each repository, and `new-repo.sh` runs it last for a new one. Needs `gh` logged in as an owner of the organization.

```bash
python3 scripts/repo-settings.py --all -n              # dry run for every repository
python3 scripts/repo-settings.py --all                 # apply
python3 scripts/repo-settings.py service-rwx           # one repository
python3 scripts/repo-settings.py my-new-repo --profile app
python3 scripts/repo-settings.py --org                 # organization-level defaults
```

## What is applied to a repository
- **Merge:** squash only; the commit gets the **title of the pull request only** (no body: `squash_merge_commit_message` is `BLANK`); branch deleted on merge; auto-merge and "update branch"
  allowed; wiki and projects off.
- **Ruleset "main protection"** (default branch): pull request required, **1 approval and a review of the code owner** (`CODEOWNERS`), stale
  approvals dismissed on a new push, conversations resolved, linear history, no force push, no deletion, and the **required status checks of the
  repository's profile**. The organization owner **bypasses** it ("always"), which today also allows a direct push (see `TODO.md`: block it).
  The release pull requests (opened by the release App) and the dependency update pull requests (Dependabot's and those of the release workflows) are approved by you, as they are another account.
- **Ruleset "tag protection"** (`v*`, `*-v*`): only the owner and the release GitHub App may create, move or delete release tags (nobody
  pushes a tag by hand). The release App is the bypass actor (`release-app-id` in the config; the same ID as the organization variable `RELEASE_APP_ID`); without it
  the release workflow could not make its tags, so the ruleset is skipped when the ID is missing.
- **Security:** private vulnerability reporting (what `SECURITY.md` points to), Dependabot alerts and security updates, secret scanning and
  push protection (a private repository on the free plan may refuse the last two: reported, not fatal).
- **Actions:** the default token is read-only (a job asks for more with `permissions:`).
- **Clean-up:** the rulesets of the repository that are not these two (a "tag protection" of a repository where the config switches it off too) and the classic branch protections (a second, conflicting set of rules; an old one with outdated check names is what left pull requests waiting) are **deleted**. Rulesets of the organization are never touched. `--keep-unmanaged` skips the clean-up; a dry run lists what would be deleted.

## Profiles: the required checks
A check must run on every pull request, or it waits forever ("Expected"). So only jobs that always run are listed (never a job with an `if` on
the path or the event). The names are `<caller job> / <called job>` for a reusable workflow, the job name otherwise (look at a recent pull
request). Profiles are in the config: `app` (`ci / changes`, `openapi`, `backend`, `frontend`, `image`, `gitleaks / scan`), `idp`, `java-lib`,
`chart-lib`, `widgets`, `platform`, `ci-tooling`, `baseline` (gitleaks only; the default for a new repository). When a repository gets its
workflows, set its profile in `repos` and run the script for it. A renamed job: change the profile, rerun.

## Organization settings (`--org` and by hand)
- By script: base permission of members `none`, creation of repositories by members off (repositories are made by owners with `new-repo.sh`).
- By hand (the API cannot): **Require two-factor authentication** (Organization settings > Authentication security).
- Also worth a look: Settings > Actions > General: allow GitHub-owned and verified creators only; require approval for fork pull requests
  from all outside collaborators.

## Changing a rule
Edit `config/repo-settings.json` (and `docs/`), merge, run `repo-settings.py --all`. A repository changed by hand in the UI is put back by the
next run: the config is the source of truth.

## Container packages
Only a release tag pushes an image, so GHCR holds releases only (no `edge`, no `sha-<7>`). To remove what was pushed before: `python3 scripts/packages-cleanup.py` shows the plan for every container package of the organization, `--delete` applies it. It keeps every version with a release tag (`X.Y.Z`, `X.Y`, prereleases) and the manifests those versions refer to (attestations, platform images: deleting them would break the release image) and deletes the rest. A package with no release version is skipped. Needs `gh auth refresh -s read:packages,delete:packages`.

The tags of a chart (`shared-helm-charts`, `portal-lib-vX.Y.Z`) are made by `github-release.yml` with a token of the release App (the caller passes `app-id` and `app-private-key`), as an annotated tag on the merged commit, and then the GitHub Release of it; the other repositories get their tags from `release-tag.yml`. So every repository has the tag ruleset.
