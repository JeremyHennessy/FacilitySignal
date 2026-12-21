# Exact CAH source observables from the existing evidence dossier

**Status:** Isolated candidate only; no deployment, public adoption, or release authorization change.

Runtime: `fdb700c207910ef764a02f963cc05a0e4905f3d5`. Main at verification: `eeffe3b846d93abdf499d26bb8611025989f4524`. Existing public shard edition: `3155a2152874f5b89767de4834b6e500dcaeed78020a6350b6078c824089c386` (FS-023). The page already had a complete survey-group link. It did not have an addressable source row or portable row links in the group/dossier CSV. The candidate adds that drill-down in the same canonical `/product/` route and retains all existing group navigation and earlier tag tools.

An exact row bookmark requires the original complete survey key (CCN, reported jurisdiction, event, date and source SHA) plus exactly one original source ordinal. If any identity field is wrong, the app does not substitute a nearby row, a broader group, a different provider, or a newer edition. The panel shows all 14 admitted structured values, original publisher link, exact one-row spreadsheet, and a link back to the complete survey. Group, historical search and dossier exports add a portable exact row URL without ambient landing-query parameters. No new data fields, data ingestion, facility linkage, enforcement determination, customer records or access change.

## Verification

- Chromium against exact candidate HTML/JavaScript/styles and only existing hash-verified Pages data at 390, 768, 1024, 1440, 1920, 2560, 3440 px. Visually inspected scoped mobile and desktop captures (390 and 1440). The exact first-party data route has no document overflow.
- Source fixture: TX CCN 451300, 2022-09-22, reported survey 3WBV21: all 6 group CSV rows matched original source values; inspected row 44602 matched all 14 fields with the exact portable link. Keyboard open, Back, Forward, reload, complete-survey return, and exactly one jurisdiction shard passed.
- Refused wrong row association, duplicate row keys, wrong edition, and wrong date. An isolated simulated 503 gave an explicit unavailable state and no row export.
- Independent national digest/readback: 45 published shards, 56,226 unique source ordinals, 10,667 memo rows, 45,559 non-memo tags, zero rows outside the exact bookmark identity domain. This is link-domain and source parity, not a national browser sweep or a count of unique inspections/current violations.
- Candidate JS parses and asset pins match. Production assets still match the prior observed deployment; main and protected workflows untouched. Full restored candidate, Site and ordinary/UTM warm-cache hosted acceptance remain pending. The existing #771 release/profile gate was not retried.

Replay: `tests/check_cah_exact_observation_candidate_20261221.cjs` (Chromium default; pass `--census` for the independent public shard check). Readback completed 2026-12-21T11:54:11.569Z.
