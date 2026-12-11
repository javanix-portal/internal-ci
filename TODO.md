# TODO of internal-ci and the organization's process

- [ ] **Block direct pushes to `main`**: set `main-protection.bypass_mode` to `pull_request` in `config/repo-settings.json` (the owner then
  merges through a pull request without waiting for the approval, but cannot push) and run `repo-settings.py --all`. Postponed while the
  projects need many small fixes (decided 2026-12-11).
- [x] **First real release of an app through the Release button** (`service-rwx`, say): write notes under `## [Unreleased]`, press the button, Done 2026-12-11 (all four microservices released through the button).
  merge the pull request, check the tag, then `app-ci` (guard, image, GitHub Release). Libraries and the chart are proven; apps are not.
- [x] **Run `scripts/packages-cleanup.py`** (plan, then `--delete`) once to remove the old `edge` / `sha-*` / untagged images (needs the scopes read:packages and delete:packages). Decided 2026-12-11: nothing is pushed from `main` any more. Done 2026-12-11.
- [x] **`ci / image` flake** (Gradle cannot resolve the `org.graalvm.buildtools.native` plugin inside `docker build`; seen five times 2026-12-11, a rerun of the failed job always passes): accepted for now, rerun by hand. If it gets worse, retry the gradle call in `deploy/Dockerfile` of the apps (`./gradlew ... || (sleep 15 && ./gradlew ... --refresh-dependencies)`).
  and on `service-pinmap` main, 2026-12-11; a rerun passes; other jobs on the same commit are green). If it repeats, retry the gradle call in
  `deploy/Dockerfile` of the apps (`./gradlew ... || (sleep 15 && ./gradlew ...)`).
- [ ] Per-repository private vulnerability reporting etc. is applied by `repo-settings.py`; check the first `--all` run for repositories that refuse a call.
- [ ] **Signed provenance of the release images (SLSA)**: add `actions/attest-build-provenance` to the release path of `app-ci.yml` and `service-idp/ci.yml` (permissions `id-token: write`, `attestations: write`; no `push-to-registry`, so GHCR gets no untagged versions) and document how to check it: `gh attestation verify oci://ghcr.io/javanix-portal/<image>:X.Y.Z --owner javanix-portal`. Postponed 2026-12-11: the images are built with `provenance: false` and `sbom: false` to keep GHCR clean (one tagged version per release); nothing verifies attestations yet.
