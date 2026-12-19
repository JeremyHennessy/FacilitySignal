# FDA MQSA: edition-pinned hospital evidence locator

December 19, 2026 UTC · FS-011 · offline qualification only. This is the dossier-facing continuation of the [FDA-first national audit](fda_mqsa_hospital_location_20261219.md), not another source inventory. It answers which **exact occurrence in the retained FDA directory** can be found from one exact public CMS hospital key. No result certifies that the two programs report the same facility, affiliated operator, parcel or current certification.

Given a strict `STATE:CCN` hospital identifier, the [locator](fda_mqsa_dossier_locator_20261219.py) requires the two previously pinned source inputs. The FDA archive and member hashes and the CMS directory hash are checked before the join. Candidate-only results identify archive, member, exact member digest, physical line, byte range and occurrence digest. The weekly publisher URL is mutable; reopening it requires a byte-identical edition. The locator does not print raw FDA fields, phone values, duplicate locations or private data. Missing exact location, name mismatch, shared location and an invalid/missing provider key produce distinct states with **no** locator. Nothing can relabel the prior historical FDA notice as current certification.

| CMS hospital-side state (not FDA row count) | Count |
| --- | ---: |
| Exact recorded name and location, one-to-one candidate only | 609 |
| One-to-one location, different recorded name | 594 |
| Ambiguous shared recorded location | 9 |
| No exact reported location in pinned FDA edition | 4,223 |
| Total CMS keys | 5,435 |

The earlier FDA-first audit counted 12 ambiguous **FDA occurrences**, not 12 CMS keys. All 609 proposed occurrences were successfully read back by both line number and byte span, with the original field comparison and line digest; no line was assigned twice. Eight negative controls passed, including malformed keys and a duplicated CMS identity. A wrong edition was rejected with zero stdout. Python compilation passed. Both original input digests were verified again against publisher/download bytes. [Machine-readable receipt](fda_mqsa_dossier_locator_20261219.json).

Example offline usage, with separately acquired original bytes: `python research/fda_mqsa_dossier_locator_20261219.py pinned_fda.zip pinned_hospital.json --provider STATE:CCN`. Omit the provider option to run the complete replay. No new source admission, public API/data, protected runtime, production assets, branch main update or relationship assertion. A future dossier integration must retain these evidence states and pass separate admission and exact browser qualification; if no stronger FDA/CMS identifier appears, the relationship must remain candidate-only.
