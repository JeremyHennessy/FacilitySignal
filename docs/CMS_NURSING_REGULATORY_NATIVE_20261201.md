# Native CMS regulatory detail — priority 2026-12-01

Owner instruction: prioritize actual CMS inspections and related regulatory data inside facility detail pages, ahead of unrelated expansion. External CMS navigation is not a substitute.

## First release: nursing regulatory history

Use independently pinned October 28, 2026 CMS PDC source releases already in the authorized archive:

| Source grain | Retained rows |
|---|---:|
| Health deficiencies | 418,682 |
| Fire safety deficiencies | 200,387 |
| Survey dates | 148,956 |
| Survey summaries | 43,931 |
| Penalties | 15,007 |
| Total | 826,963 |

Directory population: 14,686 nursing facility records. These are source observations, not distinct inspections. Never collapse citations into surveys or combine fine amounts into purported outstanding liabilities.

Public source review: CMS PDC public nursing-home dataset catalog, individual deficiency, inspection-date, survey-summary and penalty dataset records, and the CMS nursing data dictionary support reuse of the selected public structured fields. CMS public-domain guidance: https://data.cms.gov/about. The rendered dictionary version and extracted date labels differ; only fields common to the reviewed versions and the exact retained adapters are selected. Generic deficiency tag wording is not an individualized survey narrative. No patient information, private archive exports, individualized narratives, personnel or contact fields. This is a bounded field-level projection, not a blanket clearance of other archived records.

Exact same-state CCN joins apply to deficiency and penalty records. Survey dates use the source CCN (no state field); the survey summary archive preserves its previous same-state association, not original source state. Keep that distinction. Preserve original public wording, unknown or missing fields, zero values, historical date state and multiple same-day observations. No assertion of current compliance, outstanding debt, or verified corrective action from historical data alone.

The existing normalized archive does not retain every published field (e.g. source version, certain complaint/dispute/origin flags and summary footnotes); record those gaps and qualify them when the source access hold is lifted. Do not bypass the CMS HTTP 403 hold.

The new builder verifies the exact archived national and extension databases, full source counts and directory coverage, source row relationships, fixed field schemas, manifest and shard checksums. The workflow stages only the independently validated public-source projection in a candidate branch. No credentials or raw archives enter that branch. No automatic production merge or deployment. Review actual results, then connect the exact manifest to the existing facility detail page and verify ordinary and UTM/warm routes at all seven approved widths. Keep existing approved CSS/layout and all unrelated features intact.

## Next regulatory releases

1. Hospital QCOR inspection history: 284,391 retained source observations, including events, dates, tags and descriptions. Qualify exact facility joins and public fields; preserve event/citation distinction.
2. Additional QCOR provider categories: 628,073 retained observations with a reduced field set. Do not invent missing states, descriptions or tag text.
3. CMS EMTALA, QIES/iQIES/CLIA and other applicable certification/enforcement records: qualify actual archive/source coverage, identity and field-level meaning before release.
4. Retained public inspection fields that are not yet represented: recover and validate after access becomes available. Distinguish blocked from absent.

Release criterion: actual facility-linked records in the app (not counts or outbound links), checksums/coverage verified, correct historical semantics, live browser confirmation and preserved approved UI. Candidate code alone is not completion.


## Actual release evidence — December 1, 2026

- Archive readback and independent staging: run [46718158811](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46718158811), data candidate bb75c80c0d93909e15b262415d990a782ce76efb; manifest SHA-256 509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948. All 826,963 observations, 14,686 directory providers, 415 shards; zero publisher downloads and Azure writes.
- PR #336 first browser run 46721645397 failed the mobile width gate; only the new regulatory results container was constrained using the existing panel class. Corrected head 38fc7886400fb971602f398f46a565e8b03cf558 passed 46722075257 and 46722075285. Candidate evidence ZIP 15527179581 checksum 92ef84cfb96519387fc72e19da59034646e1a25d7c79fdc1683545f4ec45c58a independently verified.
- Merged fb6809d9b9ce1d63edd2f213f996b27a78c7b4b1. Pages run 46722975451, main verification 46722978520, legacy live visual 46722978552 and greenfield ordinary live run [46722978557](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46722978557) passed.
- Live evidence ZIP 15528571680 independently downloaded and SHA-256 verified: 854e23a4ee746db2eaa2f81448108970206f9b929bbaeb8e3fa5b1fe6bfc820c. report.json mode ordinary_live, PASS; 546 layout checks and 35 source/viewport regulatory CSV parity checks. All seven widths (390, 768, 1024, 1440, 1920, 2560, 3440) passed. Ordinary URL and UTM URL both passed warm reload and exact assets. 31 of 35 regulatory screenshots were pixel-identical to the reviewed candidate; four differences were confined to small text rasterization regions, not geometry. Live mobile and desktop results visually reviewed.
- Verified application asset hashes: HTML db238cb6d85bdd2f3a9e76f71818fa993cd4f18506a6108ea7f02de7969ebff3; CSS 7bc21da460eb4b917aff8fb875f810f18b8a8c6ba7b402fd6248787847d3dd14; JS 3e67f7521031ea5f5a7e4eb9b1ccfd5d7b7f67a974aee11e6e16496c59a603d4. Approved CSS unchanged. Existing root workspace not replaced.
- Bounded nursing release complete. National regulatory mandate remains open: hospital and extension source-native views, remaining field recovery, registry associations, EMTALA and other source-specific qualification.
