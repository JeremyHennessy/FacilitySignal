# Exact OPO source observation candidate

[Draft #774](https://github.com/JeremyHennessy/FacilitySignal/pull/774) adds separately shareable links to original OPO CMS source rows without replacing the survey timeline or its full export. Independently replayed all 917 sealed observations and registry returns; 1,842 bad-route checks failed closed. Exact Chromium candidate tests were added and await hosted CI; local Chromium executable is absent. Live remains on the prior survey-group view, where the Florida survey-to-registry-and-back path passed. No new source admission, release, or change to lead-owned #771.

## Scope

The existing historical CMS OPO (FS-021) download and iQIES lookup remain unchanged. Browser baseline reproducer: Issues and Risks → Organ procurement surveys → FL 10P003 / 22DEF8-H2 / 2026-11-04 → exact historical iQIES 10P003 → Back to exact OPO survey. The same group returned, with two retained memo rows (ordinal 2, E0000; ordinal 3, Z0000). It exposed only the group as a direct URL. Notes and memo labels are not deficiencies or proof of current compliance.

## Verification

- Candidate `0f00db30093d23984282a03f4f5954a32ffd6a3f` read back exact. Product JS SHA-256 `db6f8f0c03129c6fa1dafa91e93df4c3dff82ffaa4ee627fd99b0a88224a82f1`; stamped HTML `38a599155336de1e8bebdac458c99b4f12596bc3bec874feb6a7b8d5ede00d0d`; browser suite `fd397a2b9b347d714e66c0de3d72b4e1f7e884c51474582eb8d0495203f52653`. JS syntax, Python compilation and asset-stamp parity passed.
- The explicit test at the exact candidate (research/verify_opo_exact_observation_20261218.mjs) verifies the SHA-256 of the released shard and independently derives the survey membership. All 917 source rows stayed in their original survey groups, all 917 exact registry return URLs retained the row, and 1,842 negative assertions refused a context or malformed key. Old group URLs and saved survey storage remain group-grain; no owner data was read or written.
- Reconstituted previously accepted Pages artifact 17124439227, ZIP SHA-256 `030147e45cca87e29433eb152a00f34afea6032ca6cd989256f8bebc62ed47aa`, with ZIP CRC pass. The local Playwright browser did not start because the installed wrapper points to an absent executable. Do not count this as a rendered run. The hosted PR workflow is the next gate. No production branch, ownership reservation, private archive or source policy changed.
