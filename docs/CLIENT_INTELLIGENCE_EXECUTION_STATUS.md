# FacilitySignal — rolling client intelligence execution status

**Overall: OPEN.** This index supplements the master rolling register, source/field completeness register and immutable receipts; it is not a substitute for them. Update after every meaningful execution checkpoint. Preserve previous checkpoints below or link to their immutable evidence. Read current main and actual workflow results before relying on any status.

## Initial checkpoint — 2026-12-03 (17:18 UTC evidence window)

Owner approved the December 3 client-first plan and requested a permanent execution guide. This is a plan approval, not an implementation/UI approval. Source baseline read from main: `08c1fab84376415ac2277a7cf5e44fe21e0e1ccd` (#500). Exact actual deployed provenance/visual baseline not yet established by this review.

| Workstream | Current evidence-backed status | Next executable action |
| --- | --- | --- |
| CI-P0 production and CMS hospital catalog | DEPLOYED_NOT_ACCEPTED / OPEN | Diagnose and qualify the missing live verifier dependency; check active agents/PRs first. Complete actual ordinary/UTM/warm-cache seven-width provenance and screenshot acceptance. |
| CI-P1 regulatory | PARTIAL / OPEN | Reconcile CMS regulatory source/event/field inventory; prioritize lawful CMS-2567 narratives, correction/revisit linkage and omitted QCOR/nursing fields; preserve source holds. |
| CI-P2 adaptive facility dossiers | PARTIAL / OPEN | Preserve exact live baseline; design and qualify hospital/nursing profiles with native regulatory details and official quality/experience; extend to all categories. |
| CI-P3 navigation and national intelligence | PARTIAL / OPEN | Inventory all product and legacy routes and client tasks; consolidate without breaking deep links; replace technical-first dashboard hierarchy with meaningful metrics. |
| CI-P4 historical and wider CMS estate | OPEN | Reconcile archive member inventory, historical source editions, all CMS provider categories and unused qualified fields. |
| CI-P5 integrated wider intelligence | OPEN | Continue controlling A–K capabilities in dependency order; preserve all prior obligations. |

### Evidence and blockers

- [Main hospital completeness register at review baseline](https://github.com/JeremyHennessy/FacilitySignal/blob/08c1fab84376415ac2277a7cf5e44fe21e0e1ccd/research/cms_hospital_completeness_register_20261202.json): 77/77 current source archives and qualified private delivery, 22 packs; 65/77 native ordinary-live legacy-mirror acceptance recorded, 12 remaining at that exact main checkpoint. Not all CMS data or historical editions.
- [PR #494](https://github.com/JeremyHennessy/FacilitySignal/pull/494) merged `23317978ffa98f2b7d9bffd6416597251626479e`; final twelve source workspaces. [Ordinary product run 47145229065](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/47145229065) success; [open evidence PR #501](https://github.com/JeremyHennessy/FacilitySignal/pull/501), head `23778de0cf3bb7518728a23a98d408df92c4b3e9`, records 77/77 scoped legacy-mirror acceptance after independent prior review. This is pending reconciliation on main, not direct Blob serving acceptance; this guide author did not reinspect all actual screenshots.
- [Guarded deployment 47156982216](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/47156982216) at exact main `08c1fab84376415ac2277a7cf5e44fe21e0e1ccd`: qualify PASS, prepare PASS (including private Blob restore and actual restored runtime browser qualification), deploy PASS, live FAIL. Live job 144447206603 log at 17:18 UTC reports ModuleNotFoundError: No module named 'openpyxl'; artifact upload also failed because live screenshot output was absent. This is a verifier dependency failure, not proof of correct or incorrect served data. Reconcile active cutover fix/evidence and avoid competing work. Owner previously reported Pages source changed to Actions; actual deploy job succeeded, direct Blob production provenance remains unaccepted. Do not change Pages settings or retry unchanged blindly.
- Immutable final catalog delivery release `242d74c8b082dff275da926d47a376e5d6e5b9d204b01d38229066c8ce0e63bf`, receipt `400254b9b2c3987344b881a4debc2e27f517c61ca6d044fb721802ff8a157f4a`; archive/readback run 47137208120, 22 packs/3,532 shards/4,125,625 overlapping observations (not unique providers or events), per master register. Preserve field holds, including ASC NPI and update narrative/guarded cells. 
- Prior regulatory scopes per existing documentation: nursing five families 826,963 observations; hospital QCOR 284,391; ten QCOR extensions 628,073; CAH enriched 56,226 overlapping reduced CAH; EMTALA 11,772 overlapping hospital; HPT/CMP, QIES/iQIES/CLIA, OPO and public notices with source-qualified records. No assertion of full report narratives, all correction/revisit records or comprehensive regulatory completeness.
- Trusted recorded authorized-prefix metadata audit 47142675490: 190 expected source editions with matching completion/payload metadata, 1,650 objects / 12,377,344,782 bytes, two unclassified objects; no payload-wide rehash. Current catalog field reconciliation #498: 1,272 original fields, 1,252 exact archived literals, 20 restricted presence-only columns, 1,248 qualified delivered literal fields, two guarded-cell fields, 22 held fields, 90 guard-withheld metadata cells. Historical archive discovery 35 offerings, not acquired editions. Recheck latest receipts and counts before work.
- Client usability review: current product source defines five top-level nav items and many specialized workspaces; actual accessible nursing profile (Anchor Post Acute CCN 425311) exposes eight inspection-date observations, twenty health deficiency rows and one penalty/payment-denial observation alongside long separate panels; legacy Data Intelligence has technical qualification tables. Complete route inventory reviewed at source level, not every live page visually inspected. Current 48,004 directory source records across seven categories are not unique physical sites. Known narrow source-table scrolling; dashboard and dossier changes proposed, not implemented. Preserve actual approved UI and existing functionality until qualified replacements.

### Next action

Check latest main, #501 and subsequent PRs/workflows, coordinate with existing custodian and isolate the exact live verifier dependency fix if still unresolved. Do not advance main during an exact-main deployment gate; retain recovery path. After actual direct-Blob live acceptance, reconcile all 77 catalog scopes and evidence register without claiming other CMS/historical completeness. Continue independent CI-P1 source and field qualification while blocked. Then work through CI-P2–P5 in the guide; update this index and underlying authoritative registers at each meaningful checkpoint.

## Checkpoint template (append or update summary with evidence links)

- Observed UTC timestamp and owner instruction:
- Workstream / precise scope:
- Main HEAD, exact candidate SHA, actual deployed SHA / rollback ref (separate; unknown if not established):
- Official source IDs, edition, rows/fields/association counts, holds:
- Archive, delivery and independent readback evidence:
- Candidate tests, actual production run/job/artifact/hash and ordinary/UTM/warm-cache results:
- Actual inspected screenshots and widths; baseline comparisons and unresolved defects:
- Status (scope-specific, evidence-backed):
- Exact remaining blockers and next executable step:
