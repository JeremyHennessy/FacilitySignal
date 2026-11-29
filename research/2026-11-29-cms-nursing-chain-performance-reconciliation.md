# October 2026 CMS nursing chain membership versus performance

Audit only. This does not change the app membership pack, copy performance ratings into the app, or qualify a facility-level performance association.

The live October 28 membership pack contains 14,686 facility records, of which 10,227 report one of 612 chain IDs. The independently downloaded [CMS October performance CSV](https://data.cms.gov/sites/default/files/2026-10/e5f64b7f-5d6e-4aac-83b4-1f810602bd97/Chain_Performance_20261111.csv), version `13691a7a-271c-44b9-95cb-716f175c9bda` in the [official API documentation](https://data.cms.gov/quality-of-care/nursing-home-chain-performance-measures/api-docs), contained 613 rows and 51 columns. CSV SHA-256 `7778a0e4630f5329fa42299a9e92d6278b60b592efaecd422694b26cced97b11`; 145,037 bytes. CMS metadata last updated November 10, 2026; the distribution filename ends 20261111, neither date is a facility measurement date.

The extra row is the **National** reference with a blank chain ID, not a 613th chain. All 612 nonblank IDs are unique and exactly match the literal membership IDs; chain labels and reported geography counts also match exactly. Facility totals do not: the performance reference reports 14,697 nationally, while the app has 14,686 records. Summing only the 612 performance chain denominators gives 10,231, not 10,227; the entire difference of four is in these reported counts:

| CMS chain ID | App membership records | Performance facilities |
| --- | ---: | ---: |
| 279 | 22 | 23 |
| 512 | 2 | 3 |
| 525 | 18 | 19 |
| 531 | 24 | 25 |

Even the equal counts on the other 608 chains are not proof of identical facility composition. The performance file is aggregate, so the differing facilities and reasons cannot be identified from this release alone. Do not substitute one denominator for the other, attach a chain metric to a facility, or interpret either publication as a legal ownership determination. For a future source handoff, keep the edition and publisher-denominator label separate. See the [CMS methodology](https://data.cms.gov/sites/default/files/2025-06/97e4c3cd-4104-408e-8bef-24dfab14bf07/UPDATE_Methodology_Nursing_Home_Chain_Performance.pdf).

Reproduce offline with `python scripts/audit_chain_october_2026.py web/nursing-chain-evidence.json /path/to/Chain_Performance_20261111.csv`. This command verifies both SHA-256 pins, schema width, the national reference, unique literal chain IDs, and internal membership counts before comparing. Verified on both exact inputs and with a deliberately corrupted CSV (rejected). No network access is performed by the script and no performance rows are retained in this repository by this audit.
