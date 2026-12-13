# CMS hospital ownership changes: Q3 2026 dossier qualification

**Source validated, not admitted or deployed.** This is a bounded national regulatory/ownership research candidate based on production main `b03ec1736483eaea2c461ffabc594d0fa2b35d0b`. It does not affect the reserved private financial browser workflow, the nursing archive, existing admission or the public application.

## What the actual file can and cannot establish

On December 13, 2026, CMS showed **Q3 2026** as the latest edition. Its official dataset-only download produced the Q3 ZIP and `Hospital_CHOW_2026.09.29.csv` member, with 779 observations and all 23 source fields. The exact reviewed bytes and edition are in the aggregate receipt. Strict UTF‑8 decoding failed on one original high octet; the pinned qualification reader preserves it with a reversible single-byte read. This is not a blanket assumption about future CMS files.

- The member contains 663 reported changes of ownership and 116 acquisition/merger rows. No consolidation was observed in this downloaded file; that is not evidence of no consolidations nationally. There were no exact duplicate parsed rows or repeats of the separate analyst key: buyer enrollment, seller enrollment, type and effective date.
- Reported dates run from January 1, 2016 through June 1, 2026. **Q3 is the publication edition, not the event quarter.** This file has no Q3 effective dates; that does not establish there were no Q3 transactions. Historical coverage is limited to the source's current-at-extraction enrollment population, and CMS says the information is self-reported.
- Keep buyer and seller enrollment IDs, PAC IDs, NPIs, provider-type codes, legal names and reported CCNs distinct. An enrollment-state literal is not a property address. Full records should go only through the existing approved private Azure archive path; no person-level or additional-NPI files were acquired, and no raw publication is authorized here.

## Connected dossier acceptance

The audit rehashed the existing exact hospital, long-term hospital and rehabilitation directory files, tested only each side's verbatim six-character CCN/state, and kept any exact typed collisions ambiguous. Non-hospital source types, long CCNs, alternate-state matches and unlisted providers remain separately counted; no trim/truncation, name, PAC or NPI substitution. A 15-character enrollment identifier is validated but never equated to a directory key.

**598 of 779** events have at least one unambiguous exact directory candidate covering **591 distinct typed directory keys**. On 482 both sides reach the same typed key; on eight they reach different typed keys. The other 108 have just one eligible side (105 buyer-only, three seller-only). The 181 without a unique side remain visible as uncovered; a null match does not mean no transactions or lack of compliance. Same-key sides must render as two source roles on one recorded event; different keys must not be collapsed into one campus or a current ownership relationship.

The independent SQLite join reproduced all five pair counts and 595 buyer/493 seller exact-side candidates. Eleven focused tests pass, including leading zeros, other states, ambiguous typed keys, missing/bad identifiers, out-of-scope source type, dates, source SHA, exact CSV width/order and lossless non-UTF-8. The command is read-only and emits aggregate JSON only:
`python scripts/qualify_hospital_chow_q3_2026.py <publisher-csv> <directory-folder>`.

Official sources: [CMS CHOW data catalog](https://data.cms.gov/provider-characteristics/hospitals-and-other-facilities/hospital-change-of-ownership), [publisher guidance §2.1–2.2](https://data.cms.gov/sites/default/files/2026-07/Hospital_CHOW_Data_Guidance.pdf#page=7), [23-field dictionary](https://data.cms.gov/sites/default/files/2026-07/Hospital_CHOW_Data_Dictionary.pdf#page=1). The catalog alias UUID is not presented as an edition version UUID; the authenticated file member and exact digest are the pin.

**Actual remaining work:** use the authorized private Azure archive/readback path for the exact source bytes, independently review data rights and field admission, then stage a typed event-dossier integration and seven-width original-runtime qualification. This package does not do those steps, publish a dossier, infer owners, duplicate an ingestion pipeline, invoke an existing workflow or change a schedule.
