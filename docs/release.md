# The Release button

How a library or a chart is released, so that the changelog, the version files, the README examples and the tag cannot disagree:
nothing is edited by hand and no tag is pushed by hand. The tag is an output of the release, never its start.

1. **Write the notes** of every change under `## [Unreleased]` of the component's changelog, in the pull request of the change.
   `main` collects as many commits as you like; nothing is released by them.
2. **Press the button:** Actions > `release` > Run workflow: the component, the bump (`patch`, `minor`, `major`) or an exact version.
   The workflow `release-prepare.yml` runs `scripts/ci/release.py prepare` and opens the pull request `release/<component>-<version>`
   with one commit: `## [Unreleased]` became `## [X.Y.Z] (date)` (an empty Unreleased is put above it), the version is in the
   `version-files` and in the `readme-examples`. An empty or missing Unreleased does not stop it: the entry says "No changes were recorded for this release." It fails, without a pull request, when the
   version is not newer than the current one, or when a file or a prefix of the config is not found.
3. **Review and merge** the pull request. The merge is the release:
   - a repository whose publish workflow starts on a tag (`shared-java-libs`): on the push to `main`, `release-tag.yml` finds the
     component whose newest changelog version has no tag yet and pushes the tag `<component>-vX.Y.Z` on the merged commit; the
     tag starts `publish.yml` (guard, publish, GitHub Release).
   - a repository whose publish workflow starts on the merge (`shared-helm-charts`): `publish.yml` publishes the chart whose
     `Chart.yaml` version is not in the registry and creates the tag and the GitHub Release.

## The config `.github/release.json`

```json
{"components": {"web": {
  "tag-prefix": "web-v",
  "changelog": "web/CHANGELOG.md",
  "version-files":   [{"file": "charts/x/Chart.yaml", "prefix": "version: "}],
  "readme-examples": [{"file": "README.md", "prefix": "com.javanix.portal:web:"}]}}}
```

`prefix` is the literal text before the version on the line (every occurrence in the file is updated). The current version is the
highest of the latest tag `<tag-prefix>X.Y.Z` and the first `version-files` entry; a component with neither starts at 0.0.0.
`version-files` is empty when the build takes the version from the tag (Gradle `-Pversion`, npm `npm version`). The choice list of
the button is written in the repository's own `release.yml` (a manual workflow cannot build it from the config).

## The release GitHub App (once per organization)

The pull request and the tag are made with a token of an organization-owned GitHub App, not with `GITHUB_TOKEN`: what a workflow
does with `GITHUB_TOKEN` starts no other workflow, so the CI checks would not run on the release pull request and the tag would
not start the publish workflow. An App has no expiry date, belongs to the organization (not to a person), and covers new
repositories automatically.

**Create it** (Organization settings > Developer settings > GitHub Apps > New GitHub App):
- Name `javanix-portal-release` (any unique name), Homepage URL: the organization page. Webhook: uncheck **Active**.
- Repository permissions: **Contents: Read and write**, **Pull requests: Read and write**, **Issues: Read and write** (the update pull requests of
  `bump-consumers.yml` and the audit open issues; without it the token step fails with "The permissions requested are not granted to this
  installation"); Metadata: Read-only is added by GitHub. When you add a permission to an existing App, the organization owner must accept it:
  Organization settings > Installed GitHub Apps > the App > Review request.
  Nothing else (add **Workflows: Read and write** only if a release ever has to change files in `.github/workflows`).
- Where can this GitHub App be installed: **Only on this account**.
- Create it, then on its page: note the **App ID**, and under *Private keys* **Generate a private key** (a `.pem` file is downloaded).

**Install it:** the App page > Install App > `javanix-portal` > **All repositories** (so that every new repository is covered with no
further step).

**Give the workflows the two values** (Organization settings > Secrets and variables > Actions):
- Variables tab: **`RELEASE_APP_ID`** = the App ID. Repository access: All repositories.
- Secrets tab: **`RELEASE_APP_PRIVATE_KEY`** = the whole content of the `.pem` file (with the `-----BEGIN` and `-----END` lines).
  Repository access: All repositories. Then delete the downloaded file.

**Private repositories (free plan):** the organization's variables and secrets reach public repositories only, so in a private one the job
fails at `create-github-app-token` with "appId option is required". Set the same two values on the repository itself (Settings > Secrets and
variables > Actions: variable `RELEASE_APP_ID`, secret `RELEASE_APP_PRIVATE_KEY`), or with `gh`:
`gh variable set RELEASE_APP_ID --repo javanix-portal/<repo> --body <id>` and `gh secret set RELEASE_APP_PRIVATE_KEY --repo javanix-portal/<repo> < key.pem`.
`scripts/new-repo.sh` does this for a new private repository when `RELEASE_APP_ID` and `RELEASE_APP_KEY_FILE` are exported. Keep the `.pem`
somewhere safe (a password manager), since every private repository needs it once. A paid plan or a public repository avoids all this.
The App must also be installed on the repository (it is, with "All repositories").

**Rotation:** none is needed, the key does not expire. If it leaks or the owner changes: generate a new key on the App page, replace the
secret, delete the old key there. A job that fails in `create-github-app-token` means the variable, the secret or the installation is
missing (the repository is not covered, or the key was deleted).

The organization setting "Allow GitHub Actions to create and approve pull requests" is not needed.

## Connect a repository to the button (checklist)

Nothing is needed at the organization level for a new repository (the App covers it). In the repository:

`scripts/new-repo.sh <name> --release <component>` does steps 1 to 3 for a single component that is released on a tag; the checklist is also in the
`CLAUDE.md` that every repository gets from `internal-template`. By hand:

1. **`.github/release.json`**: one entry per releasable component (copy `templates/release/release.json`). Decide, for each component,
   - `tag-prefix`: `v` for a repository with one product, `<name>-v` when several share it;
   - `changelog`: the file that holds its `## [Unreleased]` section;
   - `version-files`: the files with the version number that the build reads (a `Chart.yaml`, a `gradle.properties`...), or `[]` when the
     build takes the version from the tag (Gradle `-Pversion`, `npm version`, the image build of `app-ci`);
   - `readme-examples`: every README line that shows the latest version (`{"file": "README.md", "prefix": "<the text before the number>"}`).
2. **`.github/workflows/release.yml`** (copy `templates/release/release.yml`): the choice list of the components and, when the publish
   workflow starts on a **tag**, the `tag` job (`release-tag.yml`); a publish that starts on a merge to `main` (a chart) needs no `tag` job.
3. **The changelog** of each component gets an empty `## [Unreleased]` heading above the newest entry.
4. Remove the old way: no `release-guard` is needed for a tag nobody pushes by hand, but it may stay as a backstop.
5. Document the button in the repository's own README or `docs/publishing.md` and add the component names to this document's list.
   A first release of a component with no tag and no version file in the config needs the tag of the current version once, by hand.

Repositories on the button: `shared-java-libs` (identity, web, testkit, build-support; tag job), `shared-helm-charts` (portal-lib; publish on merge),
`ui-widgets` (widgets), `service-idp` (idp), `service-skills` (skills), `service-pinmap` (pinmap), `service-rwx` (rwx); all but the chart
repository publish on a tag, so they have the `tag` job.

## Releasing internal-ci itself

**The button:** Actions > `release-ci` > Run workflow on `main` (choose `patch`, `minor` or `major`, or an exact `X.Y.Z`; `dry-run` only prints the
plan). It refuses unless the `ci` of the commit at the head of `main` is green, then runs the script below with the token of the release App
(the bypass actor of the tag ruleset, so that the major tag can be moved). Use the script by hand only when the button is not available.

`scripts/tag-release.sh <patch|minor|major|X.Y.Z> [-n]`: makes the tag `vX.Y.Z` on `main` and moves the major tag the callers use
(`v1`); a new major (`v2`) leaves `v1` alone. It refuses unless the checkout is on `main`, clean and equal to `origin/main`. `-n` shows
the plan. Run it after the `ci` of the merge is green: a merge to `main` reaches the callers only through this script.

Tests of the script: `python3 -m unittest scripts/ci/release_test.py`.
