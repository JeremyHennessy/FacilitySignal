# VA capital planning and HRSA VAST edition qualification

Checked 2026-11-28. This is source qualification, not an app release or ingestion activation. It does not alter FS-012 or the VAC3 receipt.

## HRSA VAST: historical only

The [official HRSA GIS layer](https://gisportal.hrsa.gov/server/rest/services/HealthCareFacilities/VHAFacilities_FS/MapServer/0) returned HTTP 200 for four bounded attribute queries. All used the layer's `/query` endpoint.

| Arguments before URL encoding | Result | Response SHA-256 |
|---|---|---|
| `where=1=1&returnCountOnly=true&f=pjson` | 1,657 rows, not independently deduplicated stations | `a5f02b63c2a55635b3b0a0eb456dc4cdbb6ede54ba07354acf437ff4a8e12b6f` |
| `where=1=1&outFields=VHA_EXTRDATE&returnDistinctValues=true&returnGeometry=false&f=json` | One extract value, 1538190001000 milliseconds (`2018-09-29T03:00:01Z`); no transfer-limit flag | `7be8a24ba72d8a1e1ec1c9122c2eb1f6bf2f371758b669569611cd2e17b6686d` |
| `where=VHA_EXTRDATE IS NULL&returnCountOnly=true&f=json` | 0 rows with null extract date | `618de7d9f46f3f697d827a1b6d84974760d5deda62e4e592adaa3c646602a94c` |
| `where=VHA_STA_NO IN ('519','573A4','573QK')&outFields=VHA_STA_NO,VHA_STA_NAME,VHA_PAR_STA_NO,VHA_S_ADD1,VHA_S_CITY,VHA_S_STATE,VHA_S_ZIP,VHA_EXTRDATE&returnGeometry=false&f=pjson` | Returned Big Spring 519 (parent 519) and Lake City medical center 573A4 (parent 573). Both had null street address. 573QK did not return. | `90fab02b0fe8dabef9712d0ae7e4da6682cfe45d13bc645152fd227b3b6e32ef` |

The layer can corroborate some historical station identifiers. Do not use it as a current national directory, proof of physical-site identity, or evidence that a clinic is absent now. No new joins or refresh schedules.

## National VA capital plan: plans, not procurements

[VA FY2027 Congressional Budget Submission, Volume 4](https://department.va.gov/wp-content/uploads/2026/04/Volume-4.pdf), March 2026, 9,496,345 bytes, SHA-256 `1964b57611d6883205d46a73f35e0c222daf546852926cab1f22d6460cd55186`. Bounded named sample, not a full extraction. Page numbers below are one-based PDF pages. Costs are estimated project totals printed in thousands of USD and converted to USD here.

| Station/city label | Scope, paraphrased | Total estimate (USD) | Evidence and stage |
|---|---|---:|---|
| Dallas, TX, VISN 17 | Steam and condensate system upgrade | 20,000,000 | [Page 212](https://department.va.gov/wp-content/uploads/2026/04/Volume-4.pdf#page=212), Table 5-4 priority 15, proposed nonrecurring maintenance |
| Buffalo, NY, VISN 2 | Boiler plant replacement | 47,921,000 | [Page 212](https://department.va.gov/wp-content/uploads/2026/04/Volume-4.pdf#page=212), Table 5-4 priority 16, proposed nonrecurring maintenance |
| Marion, IL, VISN 15 | Building 42 sterile processing expansion | 21,637,000 | [Pages 265](https://department.va.gov/wp-content/uploads/2026/04/Volume-4.pdf#page=265) and [321](https://department.va.gov/wp-content/uploads/2026/04/Volume-4.pdf#page=321), duplicate potential outyear project, minor construction |
| Indianapolis, IN, VISN 10 | OR and sterile processing modernization | 18,700,000 | [Pages 266](https://department.va.gov/wp-content/uploads/2026/04/Volume-4.pdf#page=266) and [322](https://department.va.gov/wp-content/uploads/2026/04/Volume-4.pdf#page=322), duplicate potential outyear project, nonrecurring maintenance |
| Big Spring, TX, VISN 17 | Community Living Center phase 4 | 16,775,000 | [Page 204](https://department.va.gov/wp-content/uploads/2026/04/Volume-4.pdf#page=204) prints a separate FY2027 request of $0; matching shorthand and estimate recur on [283](https://department.va.gov/wp-content/uploads/2026/04/Volume-4.pdf#page=283) and [340](https://department.va.gov/wp-content/uploads/2026/04/Volume-4.pdf#page=340) as potential outyear work. Treat as one planning candidate, not three. |

Table 5-4 conditions approval on final allocations, contracting timelines and feasibility. No exact native station, solicitation, award or installed equipment was verified for these five planning rows. City labels are not provider joins. Title similarity is not a procurement match: [SAM notice 36C24726R0137](https://sam.gov/opp/dba7d223c9d947d78d0e5cc9abb332fb/view) refers to Carl Vinson VA Medical Center in Dublin, Georgia, not the Buffalo project. The separately verified Big Spring testing award is not the Community Living Center phase 4 project.

Recommended use: store planning, solicitation and award as separate stages. Aggregate reconcilable occurrences without summing repeats. Require explicit project/site evidence to attach a row to a facility or move it into procurement. No UI, score, Azure, budget, or schedule changes.
