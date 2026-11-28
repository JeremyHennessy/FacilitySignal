# CMS Nursing Survey Summary cycle-1 fire safety count

This dated projection is for the Compliance tab on an exact nursing
directory profile. It is separate from multi-cycle Fire Safety Citation
rows. Cycle 1 means the most recent within the CMS October 28, 2026 edition,
processed October 1. The count is not attributed to a single standard
survey date. It is not current compliance, a count of incidents, an open
violation, evidence of installed equipment, or a physical-site determination.

Primary evidence: [CMS Survey Summary](https://data.cms.gov/provider-data/dataset/tbry-pc2d),
[CMS nursing-home data dictionary, Table 10](https://data.cms.gov/provider-data/sites/default/files/data_dictionaries/nursing_home/NH_Data_Dictionary.pdf),
and [CMS Open Data reuse guidance](https://data.cms.gov/about). Use is limited
to the attributed public CMS institutional field and existing public identifiers.

Source CSV: 9,971,572 bytes, SHA-256
2aefb25a631161fc060af82bd3fa10923356e08b93d8521f4061051e8271f687.
Nursing public directory SHA-256:
36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce.
The independent aggregate and display staging each checked the catalog and
separate query count before and after one direct CSV GET. Both pin the public
October edition, all 42 columns, 43,931 rows, unique same-state CCN and cycle,
and one cycle-1 row per each of the 14,686 approved directory records.
Aggregate confirmation SHA-256:
fb56e6202fc4cf54e7473f23024b85c2e3419c29162ec571a4d320b55c938ec2.

Compact release (web/nursing-cycle1-fire-summary.json): 163,661 bytes, SHA-256
7013f208cc98eee164bb67e52b53289012a8a9b004407fda88c5ced255dca5d8.
It contains only the prior public identifiers and the literal source count
or null: 12,177 positive, 2,506 reported zero, 3 blank. Blank is not zero.
The browser lazily admits only the exact pinned release and directory.
No raw rows or addresses are stored or exposed through this addendum.
No Azure, scheduler, or public-data refresh policy changed. The qualifier and
packager are offline, and newer releases require separate replay and review.
