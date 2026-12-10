# The Release button

How a library or a chart is released, so that the changelog, the version files, the README examples and the tag cannot disagree:
nothing is edited by hand and no tag is pushed by hand. The tag is an output of the release, never its start.

1. **Write the notes** of every change under `## [Unreleased]` of the component's changelog, in the pull request of the change.
   `main` collects as many commits as you like; nothing is released by them.
2. **Press the button:** Actions > `release` > Run workflow: the component, the bump (`patch`, `minor`, `major`) or an exact version.
   The workflow `release-prepare.yml` runs `scripts/ci/release.py prepare` and opens the pull request `release/<component>-<version>`
   with one commit: `## [Unreleased]` became `## [X.Y.Z] (date)` (an empty Unreleased is put above it), the version is in the
   `version-files` and in the `readme-examples`. It fails, without a pull request, when Unreleased is missing or empty, when the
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

## Setup (once per repository)

- The secret **`RELEASE_TOKEN`** (Settings > Secrets and variables > Actions): a fine-grained token of the owner with Contents
  and Pull requests write on the repository (or a GitHub App token). It is needed because a pull request opened and a tag
  pushed with the default `GITHUB_TOKEN` start no other workflow: the CI checks would not run on the release pull request and
  the tag would not start the publish workflow. One organization secret shared with the repositories works too.
- "Allow GitHub Actions to create and approve pull requests" (Settings > Actions > General) is not needed with `RELEASE_TOKEN`.
- The first release of a component that has no tag and no version file in the config needs the tag of the current version
  made once by hand on the right commit (`release.py current` prints what the script believes).

Tests of the script: `python3 -m unittest scripts/ci/release_test.py`.
