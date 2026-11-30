# FacilitySignal continuous product development charter

Owner directive received 2026-11-26. This supersedes prior FacilitySignal layout-preservation constraints for ordinary reversible product development, not security, data integrity, publication permissions, or verified functionality.

## Product mandate

Build a unified national healthcare facility intelligence platform for facility operators, property managers, environmental/water/infection-prevention service firms, compliance professionals, insurers and MGAs, sales teams, researchers and portfolio analysts. Organize around user objectives: discover facilities and markets, examine facility/organization evidence, compare and manage portfolios, understand regulatory history, research operational infrastructure and commercial markets, monitor meaningful changes, and trace findings to sources.

Regularly reconsider the product as if built from scratch today. Remove, merge or redesign redundant pages when useful; retain effective behavior, deep links and recoverable versions until equivalents are qualified. Do not create a page for every dataset. Use new data to improve meaningful intelligence and progressive disclosure.

## Non-negotiable evidence boundaries

Source -> collection -> processing -> entity resolution -> analysis -> application -> presentation. Distinguish source record, physical site, legal entity, candidate relationship, confirmed relationship, and national aggregate. Preserve original release, grain, provenance, missingness, applicability, units, status and time semantics. Do not equate clinical quality with building risk, historical citations with open violations, service flags with equipment installation, cost reports with purchases, or affiliation with legal title. Do not release restricted rows or change access/security merely to expand features. No unapproved paid or private-storage architecture changes.

## Development and acceptance

Inspect main, live site, latest ingestion and field utilization evidence. Prioritize user value, implement directly in a recoverable branch, test actual data and all affected user interactions, deploy via existing GitHub Pages, verify normal live URL with exact asset checks and actual desktop/tablet/mobile Chromium screenshots, visually inspect meaningful changes, correct defects, retain qualification evidence and update priorities. Do not count a commit, recommendation, or queued job as success. Preserve ongoing concurrent data work. If live verification or publisher/reuse clearance is blocked, explicitly report the limitation.

## First architectural release

Rollback baseline: main 47f2d9d12c1a56f80b5f0a16409a602abc9c804d; preceding application release 2026b4cca52bd1e58d5f28a8e2cffe3f9e5b5204, ordinary live visual run 45841346962. Subsequent data-only changes preserved. Actual live baseline reviewed: crowded navigation and dataset-first landing page. Decision: make the landing page a discovery/workflow hub; organize existing deep links under five task groups; preserve grouped mobile selection; add 2–4 exact-source saved-record comparison including qualified capacity units and same-CCN/state nursing citation aggregates. No new raw data exposure.

## Next substantive priorities

1. Improve actual provider evidence profiles using individually cleared fields from the 1,433-field routing plan; validate each source pin, value domain and reuse scope first.
2. Add comparable historical regulatory timelines and domain evidence only where source row-level publication is approved; qualify entity/organization relationships before organization profiles.
3. Improve task-specific search and comparison, map-to-profile navigation, exports and evidence-based benchmarking without inferred risk/purchasing claims.
4. Build meaningful changes/alerts and persistent research accounts only after historical snapshots, entity grain, access and storage are qualified.
5. Resolve authorized permanent private recovery storage and full-size restore. GitHub Pages remains public/static. No raw or restricted database in public repository.

## Discovery handoff candidate — 2026-11-27 UTC

Baseline main `96b7fc1c1bb6db3a9a542c4f9c7f46e2d98e8c3d`; production application files unchanged since named nursing portfolio release `488b7da2eb6520983bec780fec3cc8cbea43780f` according to repository compare. Direct ordinary live URL and real connected-browser access unavailable in this session; this is not a live verification receipt. Candidate connects selected market category/jurisdiction and legacy quick search to the existing advanced facility research workspace, retaining exact query filters and all old links. No new source data or inferred relationships, no CSS edits, storage changes or TowerSignal changes. Candidate must pass asset stamps, existing actual-data browser tests, four viewport tests including handoff counts and back/forward, and personally inspected candidate screenshots before promotion. Then follow AGENTS.md for actual live verification. Next: assess newly reviewed nursing/hospital/dialysis fields for explicitly cleared per-record public use, then expand dossiers and comparisons; do not treat the field review as publication clearance.

### Visual review correction

Current main Pages deployment run 45916174831 succeeded at the baseline SHA; live visual run 45914086119 captured the preceding identical application assets. Its four-width screenshots were inspected. Initial candidate 06da515716448c0004cec8faa6c03df7f93d2666 passed repository verification 45919812928, institutional browser 45919812933 and handoff browser 45919812953 (artifact 15164171807). Actual visual inspection at all four widths identified inherited scroll position on market-to-advanced navigation (390/768/1024), cramped quick-search evidence labels (768), and early quick-search screenshot capture. Do not promote that candidate. Corrected candidate scopes scroll reset to discovery handoffs, protects quick-search table evidence/capacity labels, waits for completed source searches and asserts bounded table scrolling and destination scroll position. Requalification and new screenshot inspection required before promotion. No data, unrelated CSS, private storage or TowerSignal modifications.

## Institutional comparison candidate — 2026-11-27 UTC

Independent next product slice based on 6c2d5c0fc078629ebc0fd3aafc989cc3a052e562. Reuse only the existing seven cleared CMS institutional flags from the exact 57,476-observation public pack (27,592 program records). Compare these fields side by side and in the existing CSV; show each applicable release, explicit publisher Yes/No, not applicable, unresolved record, or unavailable evidence as distinct states. Existing hash, full membership and domain reconciliation precedes display; on pack failure keep independently validated base provider rows and mark affected flags unavailable. No restricted nursing sprinkler/survey/SFF fields, new source publication, inferred ownership, risk score, physical-site match, or private storage changes. Test all seven values, CSV, mixed sources, corrupt pack and four viewport widths in institutional qualification; extend ordinary-live portfolio comparison verification. Keep candidate isolated until prior release verification and this exact candidate's screenshot review complete.

Initial comparison candidate 8831fbd555bcfbeb45ab3770c59fcb3268cb63eb passed runs 45920752425, 45920752373 and 45920752363; all seven source values, CSV and corrupted-pack behavior passed each required viewport. Actual artifact 15164630240 reviewed at all four widths: at 768 and 1024 the field labels scroll away horizontally despite the displayed guidance, because sticky columns previously applied only below 721px. Hold promotion. Correction makes the comparison first column sticky at wider widths without changing unrelated tables or existing mobile column sizing. Added all-overflow geometry assertions and actual viewport screenshots of institutional rows before/after horizontal scroll. Requalify and inspect this corrected revision before promotion. First discovery release verified separately at live run 45920630123; receipt recorded in PR #75.

Comparison broad gate 45921038967 failed final-provider geometry despite dedicated institutional success. Candidate correction bounds tablet column widths; retain full geometry assertion. Reconciled concurrent citation-only main 8b28adff8c70b3c0314a3110701b8fbe4dfdba53. No production promotion pending exact tests and screenshot review.

## Historical report bookmarks — 2026-11-28 UTC

This slice implements the November 26 national application guide's integrated dossiers, portfolio research and historical intelligence goals (priorities 2, 7 and 8). The current hold in that workflow is not missing capacity data: exact report links already work, but saving a facility does not save a specific historical reporting period. A bookmark closes that gap without creating another standalone workspace.

- Starting point: the existing hospital profile and exact CMS report links, reusing the already qualified national pack of 3,561 reports for 3,508 provider records.
- Purpose: let a researcher save one exact historical period and reopen it from Saved research. Distinguish a saved source reference from a saved facility, a comparison, a current capacity measure, or a monitoring alert.
- Evidence: reopen only an exact provider/state/report/release match in the qualified pack, and fail closed if the source is unavailable or has changed. Do not quietly fall back to another period or display unverified capacity.
- Storage: browser-local metadata references only. No patient data, values, addresses, account sync, private data access, Azure changes, or new raw release. Existing facility portfolio and comparisons remain separate.
- Release gate: verify ordinary mobile, tablet and desktop views, warm reload, exact report paths, independent existing portfolio behavior, unavailable and invalid states, and inspect the actual live screenshots before calling it released.
- Next: use the same guide to consolidate repeated research journeys only after verifying actual use. Consider additional bookmarkable evidence types only when their exact report identity and reuse scope are qualified.

### Exact skilled nursing report handoff — 2026-11-28 UTC

Continue the guide’s integrated dossiers, discovery navigation and historical intelligence priorities (2, 3 and 8). The historical available-beds results already show report numbers. Selecting a skilled nursing result now opens exactly that source report and fiscal period, just as hospital results do. The qualified national pack already has 13,408 reports across 12,894 provider records; this is not a new source or a claim of current capacity. Keep available beds at period end separate from total available bed-days and preserve unreported values.

Validate the exact form, provider CCN, state, and report number; no substitute report if validation fails. A report link still permits browsing all qualified periods, and Back restores the exact filters and page. Existing hospital bookmarks and saved facilities remain separate; this slice does not add nursing bookmarks, ingestion, or private storage. Require verified four-width candidate and ordinary live search-to-report checks before claiming release.

### Skilled nursing report bookmarks — 2026-11-28 UTC

Extend the guide’s dossier, portfolio research, and historical intelligence priorities (2, 7 and 8) from hospital reports to skilled nursing. Bookmark one exact historical report from its evidence card, then reopen it under Saved research. The saved evidence list distinguishes hospital and skilled nursing forms. The existing hospital bookmark key and record format do not change; errors or removal in one form must not overwrite the other form’s existing storage.

Reopen only the exact qualified source, CCN, state, report and pack edition. Keep stale references visible and removable without opening a substitute. Browser storage contains identifiers only, not capacity or facility details. No new data, account sync, private storage or patient-level evidence. Qualify the exact deployed ordinary public route and the prior hospital workflow at four viewport widths, including keyboard/focus, stale/invalid proof, return to Saved research and warm reload.

### Verified report links from historical facility comparison — 2026-11-28 UTC

Apply the guide’s dossiers, saved facility portfolios and dated evidence priorities (2, 7 and 8). A same-form historical bed comparison opens each exact CMS report with its validated fiscal dates, identifier and pack edition. Back returns to the selected comparison period, rather than silently using the default period. This keeps reported historical beds separate from current capacity and from a browser-local report bookmark.

In the two current qualified packs, the 3,561 hospital rows and 13,408 skilled nursing rows each have distinct CCN/state/start/end tuples. Where a future pack has matching multiple reports, do not select a report or show a comparison for that provider; require adjudication first. Use only the already-qualified public evidence. No new source, account, ingestion, or private storage changes. Qualify both forms on ordinary public URLs and existing history and report-bookmark regressions at four viewport widths.

### Portable CMS fiscal-period comparison CSV — 2026-11-28 UTC

Apply the guide's portfolio research, dated evidence and source provenance priorities (7, 8 and 10). Export only the currently validated same-form, same-period comparison rows, with literal CCN/state, CMS form, fiscal dates, report number, historical available-bed value and status, plus edition-pinned public report links. The links must reopen the same report without access to the sender's browser-local Saved research. Leave the separate general comparison CSV unchanged.

Keep reported zero distinct from unreported, and omit the export on unavailable or ambiguous periods. This reuses the qualified national hospital and skilled nursing packs only; no new source acquisition, public raw release, Azure change or current-capacity assertion. Qualify both forms, period changes and clean-browser evidence links on ordinary live URLs at four widths; retain previous navigation and comparison checks.

### Keep the selected comparison period on reload — 2026-11-28 UTC

For the guide's dated portfolio evidence workflow (priorities 7, 8 and 10), preserve an explicitly selected common fiscal period immediately, without creating another browser history entry. Reload must restore the same comparison and CSV selection even when no individual CMS report has been opened. A default view remains lazy and does not silently save a selection. Comparisons still require the browser-local saved portfolio; individual public report links remain portable. No change to data, storage, access, or export contents.

### Home health quality source pilot — 2026-11-28 UTC

Follow the guide's integrated dossiers and clear evidence provenance (priorities 2 and 10). For the one verified agency (D W McMillan Home Health, CCN 017143, AL), link from Sources & coverage to the exact published Medicare.gov home health quality page. The FacilitySignal directory entry and rendered publisher identity agree on provider, city, state and postal code. Keep this external source separate from the dated CMS service ZIP count already in the app. Do not copy quality or patient-experience values, infer current service availability, or generalize the handoff to other agencies without verification. No data acquisition, private storage or Azure change.

### Home health source pilot: matching named offices by identity — 2026-11-28 UTC

Extend the guide's integrated dossier and provenance workflow (priorities 2 and 10) to three independently verified home health records. The added Abilene and Lubbock offices share the same displayed agency name, but match different CCNs and postal addresses in the same state in exact rendered Medicare.gov pages. Keep their links distinct, validate the pinned directory rows, and leave another same-name office unlinked. No copied quality scores, new dataset, or inferred current care coverage. No change to Azure, existing source data or private storage.


### Public-agency home health quality source — 2026-11-29 UTC

Extend the exact agency handoff to Alabama Department of Public Health Home Care (CCN 017000, Montgomery, AL), whose rendered Medicare identity and office corroborate the unchanged pinned October 21 CMS directory. Link only that exact provider and its quality page. The page does not identify county branches, individual care locations, or statewide service reach on behalf of FacilitySignal. No quality values, new data, or storage changes. Test the existing allowlist, a wrong-state route, and four-width cold/warm views before release.

### Hospice discovery from dated CMS service evidence — 2026-11-29 UTC

Follow the guide’s evidence-first discovery and dossier priorities. Reuse the November 20, 2026 CMS Hospice ZIP Data count projection in Advanced facility search. The optional minimum combines with exact publisher main-office jurisdiction and existing search fields; it does not filter geography of care. Results remain provider-name sorted, distinguish no matched publisher record from zero, and hand off to the same exact provider’s Services & capacity evidence. CSV attaches only approved count, release and publisher link. No underlying service ZIPs, patient counts, current availability, coverage boundaries, source retrieval or Azure changes. The public source contains 278,274 rows; the already pinned sidecar holds counts for 5,790 of 6,470 exact directory providers, with 680 unknown. A missing or changed sidecar or directory fails closed instead of showing zero or unqualified results.

### Home health service discovery with dated CMS ZIP-count evidence — 2026-11-29 UTC

Follow the guide’s evidence-first provider discovery and dossier priorities. Home health service research can now combine historical reported clinical-service indicators with a minimum distinct ZIP count from the separate October 21, 2026 CMS assessment-record release. Both qualified projections reconcile to the same 12,409 pinned public provider records; the count projection contains 581,387 distinct matched provider/ZIP observations, not patient or visit totals. Only filtered searches load the approved count projection; the optional count, release and official source can travel in CSV and the provider link preserves the filter on return. Agency state is its reported office state, not the geography of services. No individual service ZIPs, current availability, service boundary, HRSA/visit evidence, ingestion, or Azure changes. Any missing or unverified count release fails closed for the combined query; the existing six-service research remains usable without it.

### Nursing building-water survey evidence pilot — 2026-11-29 UTC

In the existing nursing compliance dossier, use the exact current pinned Provider Data Catalog provider and citation release to link one manually qualified historical survey. PA CCN 395719 reconciles to exactly one national Health Deficiencies row with a January 13, 2025 Health survey, prefix F, tag 0880 (processing date October 1, 2026). The facility, CCN, survey date, and building-water context were confirmed in the actual Medicare CMS-2567 viewer, page 25 of 25. The app publishes no resident text or identifiers. A broad F880 code is insufficient for topic evidence. WI CCN 525466 has the exact August 1, 2024 F880 row and an official public viewer, but is not emitted by this pilot. This evidence is not current compliance, device-processing water, equipment inventory, or a claim about other providers.

### Building-water research handoff — 2026-11-29 UTC

Bring the existing verified PA case into Equipment & environmental research with an exact Compliance evidence handoff. Distinguish CMS's hospital A-0750 (§482.42(a)(3)) building-water guidance, CMS nursing-home F880 guidance, and FDA recognition of ANSI/AAMI ST108:2023 for medical-device processing water. These are source references, not a blanket CMS adoption claim or proof of installed equipment or current compliance. The Riverside January 13, 2025 example remains the only promoted case; no new source rows, tags or Wisconsin narrative are inferred. The handoff is held when either pinned CMS release changes, and returns to the research workspace.

### CMS reported nursing chain affiliation in saved comparisons — 2026-11-29 UTC

Reuse the independently pinned CMS October 28 nursing directory and chain membership projections in the existing saved-record comparison and its CSV. The national matched release contains 14,686 provider records, 10,227 with a publisher-reported group ID across 612 groups. Every displayed membership is exact CCN, reported state and directory identity. A blank group ID is distinguishable from unmatched/unavailable evidence and non-nursing records, and does not establish independence. Do not infer a contracting party, legal ownership, common property or current affiliation. No new public rows, comparison storage format, data or Azure changes. Use the existing chain research workflow for source and provenance drill-down.

### Official performance publication handoff in nursing chains — 2026-11-29 UTC

Give users of the existing nursing chain directory a clearly separate link to the audited CMS performance edition. Show the national directory and named-chain totals as different reference counts, and compare each exact selected group on a national basis even when its member results are filtered by state. Reuse the verified membership checksum and the #193 aggregate reconciliation; do not bundle performance rows, copy ratings or attach aggregate results to a facility. Equal counts cannot verify the same membership, and neither edition establishes legal ownership. Keep existing profiles, membership CSVs, and Azure untouched.

### Dated manufacturer processing-water example — 2026-11-29 UTC

On Equipment & environmental research, link the February 2024 U.S. Dentsply Sirona DS Implants – Trays IFU 7206-en_US Rev. 003 C as a documentary example alongside FDA recognition. Separate the page 3 Washtray Overlay step 3 instruction from the page 2 mechanical final-rinse recommendation, which does not apply to the overlay. Keep the example collapsed and voluntary; do not copy processing parameters or infer current instructions, facility practice, installed equipment, or CMS adoption. No application data, external auto-fetch, or storage changes.

### Aesculap dated processing-water source example — 2026-11-29 UTC

Use the existing collapsed ST108 examples, not a new equipment workflow. The migrated Aesculap U.S. IFU listing (SterilContainer System category, item 322) supplied the public manufacturer PDF SOP-AIC-5001592 Rev. 9.0, March 2025 (110 pages; SHA-256 `c6674904d7fea944312157fdd6d46a3dd5d9fdeb7b2324721179e3c47bcb3720`). Do not link the retired legacy URLs or substitute the December 2023 Rev. 8.0. Separate the general definition and recommendation (§4.1, pages 10–11) from the narrower PrimeLine/PrimeLine Pro direction (mechanical §4.3, page 12; manual §4.4, page 14). No procedure parameters, current instructions, installed equipment, facility-wide interpretation, CMS adoption, automatic external fetch, or storage changes.

### Historical hospital property-cost scope — 2026-11-29 UTC

Add a handoff from Hospital infrastructure to a collapsed documentary explanation in Financial report research. CMS-2552-10 historical instructions distinguish Worksheet A lines 6–10 and the three accounting columns tested by the #202 profiler; column 7 is a different adjusted measure. The test verifies logic on synthetic fixtures, not report-specific applicability or any actual archived totals. Do not impute zero from missing archive data, publish money, identify purchases, market-value estimates, or infer vendors/contracts or installed equipment. No new data ingestion, storage or application workflow.

### Provider directory to historical bed search — 2026-11-30 UTC

From the public hospital or nursing-home directory, open the existing qualified historical cost-report search with only the matching form and jurisdiction carried over. Fiscal dates and any historical measure threshold remain explicit choices; directory text searches and current reported capacity are not historical filters. The history view links back to the matching public directory. Other families and malformed scopes get no shortcut. No new source data, money, storage, or capacity attribution.

### Bounded historical bed search exports — 2026-11-30 UTC

Export only the currently visible page (at most 25 exact qualified CMS report rows) after an explicit form, period and query. Include the existing site's exact report identity, fiscal dates, available-bed value, reported/not-reported status, and edition-pinned public dossier link. A blank value does not mean zero. Do not include monetary costs, hidden report rows, separate source archives, or imply current occupancy. No new data, requests, storage, or changed historical qualification.

### Find a provider within historical available-bed search — 2026-11-30 UTC

Follow the guide’s evidence-first discovery and dossier priorities. Within the existing exact form and fiscal period, optionally combine matched CMS directory-name text or a literal six-character provider CCN with jurisdiction and historical bed evidence. Keep leading zeros, distinguish the directory name from the historical cost-report name, and retain the filters on paging, reload and return from an exact report. The page export remains limited to matched visible records. No new source, data, Azure or current-capacity inference.

### Explore the same fiscal period from an exact report — 2026-11-30 UTC

Continue the guide’s dossier, evidence-led discovery and historical capacity priorities. In a hospital or skilled-nursing historical cost-report dossier, link a verified report to historical bed search for the same exact fiscal dates, CMS form and publisher-reported state only when another exact matched provider in that state reported the period. The search does not carry the original facility’s name, CCN or bed threshold. Browser Back returns to the exact report. This is contextual report lookup, not geographic or ownership matching, current capacity, a ranking, or a new data release.
