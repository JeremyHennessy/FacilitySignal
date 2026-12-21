# Same reported cooling tower system: exact retained registrations and inspection rows

Checked 2026-12-21T10:52:49.848Z. Isolated candidate runtime `0a649ec1cdec7fda065c6950817e6b52b27cc8d0`; main `eeffe3b846d93abdf499d26bb8611025989f4524` and hosted product unchanged. Public qualified NYC property evidence only.

## Product behavior

From either a retained registration or inspection row, the new panel shows both source families for the same nonempty reported system ID and exact existing building/BIN and lot/BBL pair. Matching is whitespace-trimmed and case-sensitive; it does not normalize punctuation or substitute a different system. The records remain separate rows and link to the exact dataset edition. Missing matches are unknown coverage. It does not infer which listed organization owns equipment, present activity or compliance, the number of distinct inspections, a test result or an illness linkage.

A portable CSV contains only eligible exact links, source identity, retain date and reported fields listed in its header. URL search parameters are stripped. The resolver uses the loaded edition digest so a December 14 exact link cannot silently redirect to the later data. The previously displayed exact source detail and source export are unchanged. No new source acquisition or storage changes.

## Scoped browser verification

Exact candidate asset Git blob IDs and index cache fingerprints checked. Desktop Chromium drove the isolated candidate against two exact SHA-256-verified public Pages packs. All seven widths (390, 768, 1024, 1440, 1920, 2560, 3440 px) matched the exact expected source rows for site `row-p34g.i6qc_3sqj`, property `1087284/1014620005`, system `2000010073`: 14 matching rows and 25 other-system rows excluded. No page-width overflow. At 390 px keyboard activation opened a registration, browser Back restored the prior inspection, and the exact CSV opened in a fresh page without a campaign query parameter. The December 14 archived site `row-4p8q~27qq~fcmn` had 14 rows; its drill-through and CSV stayed on the archive. One real active inspection-only case showed the explicit no-matching-registration state. No naturally missing-ID inspection was found by this fixture selector; its guarded UI is not represented as browser-tested. The first QA iteration's literal URL glob failed on encoded tildes; decoded exact query assertions corrected the test, not the product.

Reproduce with `scripts/qa_same_reported_tower_system_20261221.cjs`. This is scoped browser evidence, not restored-runtime or guarded production acceptance. Main and the existing custodian were untouched.
