# Open CI and repository work

Reviewed against the current workflows, scripts and configuration. Completed release/package-cleanup entries have been removed.
GitHub settings and remote workflow results were not queried during this review.

## Deferred decisions

- **Direct pushes to main:** `main-protection.bypass_mode` is still `always`. The owner postponed switching to
  `pull_request` on 2026-12-11. When that decision changes, update the config and apply repository settings.
- **Signed image provenance:** postponed 2026-12-11. Release builds explicitly set `provenance: false` and `sbom: false`.
  Before enabling attestations, agree the verification workflow and package-retention behaviour; see [release documentation](docs/release.md).
- **Intermittent Gradle plugin resolution during Docker builds:** accepted 2026-12-11 with manual job reruns.
  Revisit if it recurs often enough to investigate; no unconditional retry layer is required by the current decision.
