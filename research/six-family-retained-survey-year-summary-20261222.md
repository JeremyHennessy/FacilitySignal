# Annual summary for six retained CMS survey families (review candidate)

Review parent `7439ecadf37d6d14a14a1aa5cb08b7d1a8ee8e76`, guarded main `eeffe3b846d93abdf499d26bb8611025989f4524`. The existing national additional-survey browser shows its total and 25 groups at a time. An underwriting or supplier researcher could not see which years those matching records covered without paging or reaggregating the row export.

**Review survey years** now gives an annual drill-down in the already-admitted reduced Transplant, Rural Health Clinic, FQHC, X-ray supplier, PRTF and CORF archives. It separates unique reported source identifiers within the year, groups, source rows, memos and non-memo tag rows, with first and last retained dates in scope. A year narrows, rather than widens, existing date bounds and preserves the selected identifier/record-kind filters. It resets pagination and requires the original source edition before opening groups; ambiguous or stale editions do not substitute current data. The CSV removes query-string tracking and provides edition-pinned links. It supplements the existing exact group/per-observation and original-row exports.

The view does not infer source state, verified property identity, repeat deficiencies, current compliance, clinical quality or missing inspections. Counts are restricted to the selected source archive, and identifiers may recur across years. No new source, acquisition, private payload or publication authority was added.

## Public source and browser verification

The independent parser rehashed each public source manifest and shard. The bounded national FS-027 mixed-group window (2022-05-01 through 2026-08-26) had 54 survey groups and 153 source rows: 54 memos and 99 non-memos. The 2026 slice contains nine groups, 25 rows, and retained dates 2026-01-15 through 2026-08-26. The 2023 slice has 15 groups across 13 identifiers; group count and provider count are not interchangeable. The 2022 drill-down retains the original May 1 lower bound and the 2026 drill-down the original August 26 upper bound. The exact PRTF case 16L008 retains source groups from 2022, 2025 and 2026. The scoped exact identifier browser used only the one relevant shard; the bounded national case verified all 32 pinned FS-027 shards before showing a summary.

The exact isolated Chrome overlay passed one-width absence on the parent, exact source comparisons at 360, 390, 768, 1024, 1440, 1920, 2560 and 3440 px across all six archives, national rows at 390 and 1440, and exact CSV plus keyboard and Back/Forward/reload drill-downs at 390 and 1440. Tested source-edition rejection made no shard request. One initial harness assertion captured the previous same-route table before the year-filtered render; the corrected harness waits for the edition-pinned links. Product bytes were unchanged by that test correction.

Candidate JavaScript Git blob `952d99baa90a12a70e1511b9413a12b922ef9431`, HTML `653f2c1d5a9dc84f421a69f8790c25930430187b`, asset stamp `85bf3b1d090e56b2`. Both hosted styles and both runtime asset blobs remained unchanged. This is isolated candidate verification, not restored-runtime acceptance, a merge or deployment.

Replay: `node scripts/check_six_family_retained_survey_year_summary_20261222.cjs` with `PLAYWRIGHT_MODULE` and `BROWSER_EXECUTABLE` pointing to an existing Playwright installation and Chrome executable.
