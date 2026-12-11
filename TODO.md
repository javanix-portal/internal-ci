# TODO of internal-ci and the organization's process

- [ ] **Block direct pushes to `main`**: set `main-protection.bypass_mode` to `pull_request` in `config/repo-settings.json` (the owner then
  merges through a pull request without waiting for the approval, but cannot push) and run `repo-settings.py --all`. Postponed while the
  projects need many small fixes (decided 2026-12-11).
- [ ] **First real release of an app through the Release button** (`service-rwx`, say): write notes under `## [Unreleased]`, press the button,
  merge the pull request, check the tag, then `app-ci` (guard, image, GitHub Release). Libraries and the chart are proven; apps are not.
- [ ] **Prove the fan-out** (`docs/dependencies.md`, decided 2026-12-11 instead of Renovate): released `web`, `portal-lib` and `widgets` are not bumped in the apps yet (`web 0.1.5`, `portal-lib 0.3.2` are newer than the pins). At the next release of each producer check that the pull requests `deps/<component>-<version>` open in the consumers (the first run of `bump-consumers.yml` is untested on GitHub; especially `helm dependency update` for `portal-lib` and the npm lock file for `widgets` with the `GITHUB_TOKEN` of `ui-widgets`). To catch up now: run the script by hand or release again. Check the weekly `consumers-audit` run once.
- [ ] **Run `scripts/packages-cleanup.py`** (plan, then `--delete`) once to remove the old `edge` / `sha-*` / untagged images (needs the scopes read:packages and delete:packages). Decided 2026-12-11: nothing is pushed from `main` any more.
- [ ] **`ci / image` flakes**: Gradle fails to resolve the `org.graalvm.buildtools.native` plugin inside `docker build` (seen on `service-rwx`
  and on `service-pinmap` main, 2026-12-11; a rerun passes; other jobs on the same commit are green). If it repeats, retry the gradle call in
  `deploy/Dockerfile` of the apps (`./gradlew ... || (sleep 15 && ./gradlew ...)`).
- [ ] **`shared-helm-charts`: the tag by the release App** so that the tag ruleset can be turned on there (its `publish.yml` makes the tag with
  `GITHUB_TOKEN` through `github-release.yml`): make the tag with the App token (the `tag` job of `release-tag.yml`) and let the publish run on it.
- [ ] Per-repository private vulnerability reporting etc. is applied by `repo-settings.py`; check the first `--all` run for repositories that refuse a call.
- [ ] **Signed provenance of the release images (SLSA)**: add `actions/attest-build-provenance` to the release path of `app-ci.yml` and `service-idp/ci.yml` (permissions `id-token: write`, `attestations: write`; no `push-to-registry`, so GHCR gets no untagged versions) and document how to check it: `gh attestation verify oci://ghcr.io/javanix-portal/<image>:X.Y.Z --owner javanix-portal`. Postponed 2026-12-11: the images are built with `provenance: false` and `sbom: false` to keep GHCR clean (one tagged version per release); nothing verifies attestations yet.
