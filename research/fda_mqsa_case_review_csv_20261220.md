# FS-011: portable exact historical mammography case review

December 20 UTC · Review-only customer-workflow candidate. An underwriting or diligence reviewer can take one historical FDA notice into a spreadsheet, export just the exact event they selected, and retain enough identifiers to reopen that event later. This is not deployed, a new FDA source admission, or a public/authenticated download endpoint.

[CSV projection](fda_mqsa_case_review_csv_20261220.mjs) routes through the [existing exact event and source checks](fda_mqsa_explicit_event_identity_20261220.md) rather than copying labels from a notice header. One row represents one dated source observation. The report date and the action date are distinct columns; coincident event dates are not merged. The tabulation retains native notice and event IDs, FDA attribution, exact original notice links, historical state only, and a CMS candidate key only when a reviewer explicitly selected a qualified review association. Use the stable case and event identifiers together: date alone is not an exact record selector. FDA IDs and CMS codes are cross-system identifiers, so spreadsheet imports should set those columns to Text.

Examples verified against the five held fixtures:
- The 2020 Ochiltree rescission and notification are separate rows even though issued on the same day. The optional CMS review row is explicitly an unverified name and address candidate.
- The New Jersey FDA revocation row keeps the expressly named 247764; other same-notice actions have a blank event subject, and no action inherits a CMS key.
- Phelps can carry its review candidate; differently addressed Ste. Genevieve and abbreviation-only Palo Pinto cannot be forced onto a dossier. Standalone source views remain available in this review projection.

No public export is possible through this module; there is no receiver-facing deep link into FacilitySignal for this held source. Wrong facilities, duplicates, date-only picks, and public requests produce no CSV. CSV cells are quoted, preserve special characters, and prefix formula-like values before spreadsheet interpretation. [Replay](verify_fda_mqsa_case_review_csv_20261220.mjs) passed 282 assertions across 31 historical observations, including every case/event re-selection and expected refusal. No browser/deployment claim or change to the protected release gate.
