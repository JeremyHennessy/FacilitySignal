# CMS Special Focus publisher edition: exact nursing directory coverage

December 19, 2026 UTC · offline source qualification; no product admission.

**A new, source-faithful dossier input is feasible from the regulator's own posting.** Independently replayed 661 rows covering 645 exact state/provider-number keys. Every row has one and only one matching provider in the already-published October 28 nursing directory. A one-status-per-provider model would be wrong: the source lists 16 keys in two tables in the same posting.

| CMS table | Meaning within this posting | Exact joined rows |
|---|---|---:|
| A | Listed as a current program participant on the posting date | 88 |
| B | Listed as a program graduate; historical listing | 129 |
| C | Listed as no longer participating; does not distinguish involuntary termination from voluntary departure | 3 |
| D | Listed as a candidate, not evidence of selection | 441 |

The cross-table overlaps are A+D (2), B+D (13), and C+D (1). This edition has no exact duplicate within a single table. The rows with overlap are not collapsed or resolved by taking the apparently latest/more severe category. There are six alphanumeric provider identifiers, all preserved and matched exactly. No name, street, ZIP, numeric coercion, state-only or other fuzzy association is used. In particular, all three table-C keys still occur in the directory snapshot. Directory membership is therefore not independently sufficient to establish current certification, operating status or participation, and the C posting is not proof of closure. Nonappearance would not mean good standing.

## Evidence and reproducibility

- [CMS official Special Focus posting](https://www.cms.gov/files/document/sff-posting-candidate-list-november-2026.pdf), 1,283,165 bytes, SHA-256 `581c28e550f7c8114341a634514b95b25cd6099bf9c272adecdfe30e332a2d75`. The title says November 2026 and each printed table page says updated December 2, 2026. Keep these two labels distinct; PDF metadata is not the effective date.
- [CMS source page](https://www.cms.gov/medicare/health-safety-standards/certification-compliance/nursing-homes) links the posting and separately publishes program guidance and archive. The PDF's interpretation section distinguishes participant, past graduate, departure and candidate; source updates can lag.
- [Exact already-published nursing directory](https://github.com/JeremyHennessy/FacilitySignal/blob/eeffe3b846d93abdf499d26bb8611025989f4524/web/public-directory/nursing.json), release October 28, 2026; 14,686 directory rows; SHA-256 `36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce`; Git blob `35274944fb33e1a617b6e029e8c1a837f3ad97ad`.
- [Aggregate-only replay](qualify_sff_publisher_edition_20261219.py): rejects different input bytes before parsing; validates 15 table pages against layout and a separate physical provider-column box extraction. Verified page/table/edition labels and provider sequence. Rendered PDF pages 9 and 10 independently to check the departure and candidate table structure. Five fixture tests address positive exact identity, duplicate, wrong-state, leading-zero and alphanumeric cases; a one-byte PDF change separately failed before parsing. No row payload is included in this branch.

## Admission boundary and next action

This is a different source from the restricted Care Compare snapshot field. The [local-only snapshot decision](https://github.com/JeremyHennessy/FacilitySignal/blob/eeffe3b846d93abdf499d26bb8611025989f4524/docs/INSTITUTIONAL_SEARCH_QUALIFICATION_20261126.md) remains binding: the held field was not read, exported, inferred, published or used in the joins. This posting has not been admitted, and no product files, Azure objects, schedules, deployment workflows or production were changed. No other months were checked. The existing #771 protected release reservation is independent and unchanged.

If this source is separately admitted through the existing process, retain one occurrence per publisher edition, table, page and row under an exact state/CCN dossier key, link the publisher page, report all overlapping observations, and label the publisher update date. Start with the four scope-correct table descriptions and the test cases here; keep row admission and cross-edition transition inference separate. Do not convert a PDF observation into a current risk grade, enforcement finding, program selection, property relationship, or newly lost participation without separate evidence.
