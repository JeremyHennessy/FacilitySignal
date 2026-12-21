# Inspect NYC building evidence changes in the facility dossier

Checked 2026-12-21T11:21:52.427Z. Isolated candidate runtime `25c90d2b32712da76281051b4c15e0fe6f46c4ba`; main `eeffe3b846d93abdf499d26bb8611025989f4524` and hosted product unchanged.

## Product behavior

The existing five-family building-edition comparison had totals and a CSV but no direct way to inspect exactly which records differed in the browser. The building panel now opens a bookmarkable comparison, lists exact changed source rows, and supports filters by dataset and by current-only versus December 14-only. It uses the original occurrence-based reported-field comparison. Row ID changes alone are not treated as evidence changes. A reported update can appear once on each side; neither side implies an event, closure, compliance or ownership. Both editions must match the same reported city record, BIN and BBL; no fresh data is fetched before the comparison is opened. No new source or ingestion permission.

Each row opens its own digest-bound evidence in the existing exact detail page. There is a direct return link to the same expanded building comparison; filter choices reset on return. URLs in the existing full CSV omit browser query parameters. Failed archive verification displays no partial row result or CSV. A completed comparison with no changes is stated separately from archive failure.

## Scoped browser verification

An independent occurrence count over both digest-pinned public editions reproduced 8 changed rows at city site `row-p34g.i6qc_3sqj`, property `1087284/1014620005`. All seven viewport widths (390, 768, 1024, 1440, 1920, 2560, 3440 px) verified the list without document overflow or page errors. At mobile width, both dataset and edition filters applied, keyboard activation opened one current and one archived record on the proper digest, direct return reopened the comparison, and all eight exported CSV links retained exact row IDs and pack digests without tracking parameters. One real matched property showed no differences, and a deliberate archive-only 503 withheld all outcomes. The real main fixture had eight items; the >20-row pagination boundary was not exercised by this replay. Exact candidate asset Git blob IDs, JS parsing and browser cache pins passed. Public hosted asset hashes were read separately and unchanged.

Reproduce from `scripts/qa_city_building_change_rows_20261221.cjs`. This is scoped isolated browser verification, not full restored runtime or production acceptance. Existing release and custodian stayed unchanged.
