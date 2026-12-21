# Portable exact links in saved survey comparison downloads

**Status:** Isolated candidate only. Executable [707c23cb3d5e](https://github.com/JeremyHennessy/FacilitySignal/commit/707c23cb3d5e148e12da884ce429532d30c824fb) atop 9d808f7fd983c37a71fd9ba3dbae650be0a4b1f7; main remains eeffe3b846d93abdf499d26bb8611025989f4524. No release dispatch, promotion, private archive access or source admission.

## Confirmed customer defect

When downloading **Export historical survey comparison** from the saved comparison without a date range, the three qualified example rows included only fragment links such as #hha-regulatory. A spreadsheet opened on its own cannot resolve them. Reproduced at 390 and 1440 px in Chrome on the exact prior branch. The corresponding source line is also present in exact main; browser test preflight read the actual hosted assets below. The explicit date-range CSV already had portable URLs.

## Correction

Append exact_evidence_url after the existing 11 fields. The existing evidence_path fragments remain byte-compatible. The new field resolves the same edition-pinned route against the served origin and path, excluding the outer campaign query and local saved portfolio parameters. Unavailable, unmatched, unqualified and unsupported entries receive no invented links. No route, source matcher, CSS, or dataset changed; HTML only updates the script cache key.

## Verification

Chrome checked exact Git-pinned runtime assets, exact published CMS directory, survey manifests and Texas shard seals, and actual downloaded CSV at 360, 390, 768, 1024, 1440, 1920, 2560, 3440 px. All eight downloads matched the independent source reconstruction: three exact links and one unsupported nursing record with both link columns blank. A fresh browser context without a saved portfolio followed all three exported URLs to the actual evidence routes:

- cah-regulatory, CCN 451370, event KMEH11, 2026-08-19.
- hha-regulatory, CCN 679141, event 31C24B-H1, 2026-08-17, State Agency.
- hospice-regulatory, CCN 451743, event 65B05-H1, 2025-03-31, State Agency.

An injected home-health shard HTTP 503 blocked only that record's links and kept the other valid rows. The existing date-range export still matched all 28 retained-group export rows. Checked no page overflow; inspected a 390 px screenshot; no browser errors. Executable syntax and asset cache stamps verified. These are isolated candidate tests with published data, not restored-runner or hosted release acceptance.

Hosted blobs read back: product/client.css e116a92009dc94850d6b8097d2fea79bd2de444e; product/index.html 32dde5b4caa672266cdfb9025416a8b6a8f99535; product/product.css 8d928d6f977fd942e991ef088c6884f85d0d84f0; product/product.js f23dd54feebc92bf97a5baa043658ab0dfea8c3f. The separately owned #771 restored-runner [50148797391](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50148797391) still skipped its qualifying job. Preserve last fully accepted release f4bc59c12181a548c30cb47f88a623b2c3e4ec36; do not promote this branch in place of the guarded queue.

Reproduce with [prior browser test](../scripts/reproduce_saved_survey_comparison_relative_evidence_20261221.cjs) and [candidate browser test](../scripts/check_saved_survey_comparison_portable_20261221.cjs), using Chrome and the existing Playwright runtime.
