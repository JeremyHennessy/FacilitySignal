# CMS hospital ownership changes: 2026 edition history

**Qualification only.** The official [CMS Hospital Change of Ownership catalog](https://data.cms.gov/provider-characteristics/hospitals-and-other-facilities/hospital-change-of-ownership) supplied the three main Q1–Q3 2026 editions in one ZIP. Open **Download → All Datasets and/or Resources**, use Q1–Q3 2026, and select only the three **Hospital CHOW** main datasets. No additional NPI or owner files were collected. The exact digests and byte sizes are in the [aggregate receipt](../research/cms_hospital_chow_2026_edition_history.json); its Q3 member is byte-identical to the independently downloaded [first Q3 qualification](CMS_HOSPITAL_CHOW_Q3_2026.md). ZIP packaging may vary in future exports; this run pins the observed ZIP and its exact members rather than accepting a changed download silently.

| Editions compared | Identical shared keys | Same key, changed source fields | Prior only | Later only |
|---|---:|---:|---:|---:|
| Q1 → Q2 | 725 | 17 | 13 | 30 |
| Q2 → Q3 | 739 | 24 | 9 | 16 |
| Q1 → Q3 | 696 | 37 | 22 | 46 |

The 755 + 772 + 779 rows yield **2,306 edition observations but only 801 distinct provisional keys**. **733** keys appear in all three editions, and 22 earlier keys are absent in Q3. Appending quarterly files as separate transactions would materially overcount. Dropping earlier editions loses real source observations. The 16 keys present only in Q3 have effective dates in **2025 or 2026**, and none of the actual Q3 edition's effective dates fall after June 1, 2026. These observations do not establish when a transaction happened beyond the reported effective date, when it became public, whether a discrepancy is a correction, why a key disappeared, or who currently owns a facility.

## Contract for a future admitted dossier

Retain every `edition + exact member SHA + logical CSV record ordinal` observation. Within this family of files, the **provisional comparison key** is exact ordered buyer/seller enrollment identifiers, transaction type code and reported effective date. It is not a CMS event ID, facility directory key, title evidence or source-authorized continuity record. Byte/row identity for original evidence and field equality across parsed records are separate. Do not reorder the two parties, trim or case-fold identifiers, group on names, silently select one row when a key is ambiguous, or attribute an edition discrepancy to a correction. Q1→Q2 already shows three exact ordered party pairs with both unmatched old and new keys, so a change in kind or date is not safe to paper over by matching the parties alone. The second case requires an explicit continuity decision, not an automated merge.

For a later authorized UI prefer one analytical grouping per unambiguous key with separately labeled source observations, edition-only presence and disagreements, alongside the already verified typed role matching. Do not count edition appearances as ownership events, imply an original dataset was superseded, or call absent data “no transactions.” The independent public browser check confirmed the current Organizations panel still exposes reported nursing-chain affiliation and does not serve this historical hospital ownership dataset.

## Verification and release boundary

`python scripts/compare_hospital_chow_2026_editions.py <exact-publisher-zip>` reproduces this aggregate. The 19 focused tests (11 existing, eight new) passed. The separate SQLite reconstruction using CP1252 and independent joins/EXCEPT reproduced the three edition comparisons, total key count and all five observed presence patterns. The checked high octet maps identically in CP1252 and Latin-1; no replacement characters were inserted. Only source digests and counts are in this branch addition; no raw or row-level records, public admission, production change, private financial dispatch, or Azure operation was performed.

Next: admit the exact editions through the existing authorized private archive/readback and explicit field/source decision. Only then qualify a connected dossier and exact original release. Preserve the reserved financial main and existing custodian.
