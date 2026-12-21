# Reported correction evidence in nursing facility briefs

2026-12-21T21:53:28.396Z · isolated public-evidence candidate, not deployed.

Existing public and saved facility comparison briefs report survey and penalty dates, but did not expose the distinct dates CMS reports for individual health and fire findings. The existing nursing brief builder now adds four explicit metrics: each family’s count of rows with a usable reported correction date and its latest reported correction date. The date drill-down opens the existing exact provider chronology, on that field and date only, retaining tied source positions. The count drill-down opens the same field across the retained edition. A source outage, no retained rows and no usable date remain distinct. No count implies confirmed repair, closure or present-day compliance. No new data admission or role permission. Correction links in CSVs omit ordinary browser tracking parameters; the rest of the existing CSV contract is unchanged.

## Focused verification

Pinned published nursing directory, regulatory manifest and exact shard bytes independently reproduced NY 335148 health count 30/latest 2026-04-22 and fire count 25/latest 2026-04-24; AZ 035070 health count 19/latest 2026-05-25 and fire count 6/latest 2026-03-09. Eight-width isolated Chrome QA, including a 360 px test that returned a fixture-only HTTP 503 for NY-0. The failure withheld NY values without replacing them or changing verified Arizona rows. CSV independently matched all eight added metrics, source hashes, limits and exact provider links at 360, 390 and 1440 px. Verified chronological axis, same-day filter and Back on mobile; screenshot inspected. This fixture directly exercised the shareable report, not a separate individual or saved-portfolio workflow. No viewport overflow or unhandled exceptions. JS `b21c665a039d77eb5ae6a90356865c09ffe3b69f`; HTML `ba950004944bc00ae7eba6e1b32869ae31357f1d`. [Replay](../scripts/check_nursing_brief_reported_corrections_20261221.cjs).

Main `eeffe3b846d93abdf499d26bb8611025989f4524` and hosted production unchanged; no restored qualification, public promotion or Azure change.
