# FDA MQSA locations: exact offline hospital association qualification

December 19, 2026 UTC · existing source register **FS-011**, previously documented, not tested. Evidence only. No protected workflow, application, clinical notice, raw source, public admission or current certification flag was changed.

## Source identity and scope

- FDA's [public facility directory](https://www.fda.gov/radiation-emitting-products/mammography-information-patients/search-certified-mammography-facility) links the [weekly FDA ZIP](https://www.accessdata.fda.gov/premarket/ftparea/public.zip). Direct retrieval returned HTTP 200; last modified December 14, 2026 10:28:36 UTC. ZIP 337,564 bytes, SHA-256 `79c9367625b5549308636c0a4cdc3856bf3f0d7f72d7a2bef14e0c0dbebb9020`. Its only member `public.txt` is 955,877 bytes, CRC32 `4ed68376`, SHA-256 `0a0fc70e446874e6598e7830836284f7a5142181ad7bab36d45bca97dfa9cdb6`.
- All **9,136** lines are nine **pipe-delimited** fields in the publisher's stated order, not a fixed-width layout. The first address field reaches 63 characters in these bytes even though FDA's displayed table states 50; slicing to advertised widths is unsafe. Both parsers agree on every row. 58 distinct location codes include states, DC, territories and military postal codes. Do not treat row count as a distinct facility-ID count; there is no such identifier in the listing. FDA excludes VHA, does not consistently distinguish mobile from stationary, and asks readers to verify current certification separately.
- The [published CMS hospital directory](https://github.com/JeremyHennessy/FacilitySignal/blob/eeffe3b846d93abdf499d26bb8611025989f4524/web/public-directory/hospital.json) is release 2026-11-12: 5,435 records, SHA-256 `222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a`. National FDA [December 1 statistics](https://www.fda.gov/radiation-emitting-products/mammography-information-patients/mammography-quality-standards-act-mqsa-national-statistics) report 9,142 facilities for that separate date; do not reconcile its count by imputing six unobserved facilities or assign national equipment/inspection numbers to each directory row.

## Exact conservative reconciliation

Normalize case, punctuation and a short street/suite-abbreviation list; retain the suite, names, city, state and literal five-digit ZIP. Suppress conflicting full postal extensions when both are present. Use a one-to-one rule across both source sets for candidate labeling. Those matches still lack a verified shared source identity: the imaging facility may be a service, legal operator or site at the hospital rather than the CMS-certified entity.

| FDA source-row disposition | Rows |
| --- | ---: |
| Unique listed location and same normalized name; candidate only | 609 |
| Unique listed location but different normalized name | 594 |
| Shared/ambiguous reported location | 12 |
| No exact CMS hospital location under this rule | 7,921 |
| Independently confirmed same-facility links | 0 |

There are 26 duplicated normalized locations across the whole FDA file; only some intersect the CMS directory. The result is a conservative research shortlist, not recall/completeness: independent outpatient and other sites may properly be absent in the hospital-only file. A SQLite group-join independently matched all four disposition totals. Ten synthetics verify ambiguous buildings, unit and full-postal conflicts, missing/extra columns, and leading zero. Substituting the CMS file for the FDA archive was rejected before output.

## Keep historical notices separate

The [FDA Monterey notice](https://www.fda.gov/radiation-emitting-products/mqsa-reports-and-safety-notifications/mammography-problems-mammography-center-monterey-monterey-california-fda-safety-notification) supplies separate dated events: FDA inspection December 16, 2025; ACR accreditation revocation December 17; FDA certificate recorded no longer in effect December 22; review report June 11, 2026; FDA notification order June 22; public safety notice August 28. Do not relabel one actor’s event as another actor’s, replace the inspection date with notice date, or infer a current enforcement status from the notice. The exact published name and suite-bearing address in that notice have zero matching occurrences in the December 14 listing. **That absence is not evidence of current closure, ongoing sanction or operator continuity.** The notice and directory have no confirmed shared facility link in this audit.

The [offline verifier](qualify_fda_mqsa_directory_20261219.py) emits only aggregates; no contact values, FDA rows or source bytes were committed. This advances FS-011 from URL discovery to exact input and candidate association qualification on the evidence branch. The existing reuse review and publication gates remain open. Main and hosted asset revisions remained unchanged.
