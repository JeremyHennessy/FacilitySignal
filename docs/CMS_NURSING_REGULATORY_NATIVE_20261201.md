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
