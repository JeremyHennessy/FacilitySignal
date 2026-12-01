# Master corrective action — execution checkpoint, 2026-11-30

**Overall program: PARTIAL.** This is a continuation checkpoint, not a completion declaration. Original 176 source identities remain intact. All archive counts are evidence observations, not unique facilities, organizations or public rows.

## Verified work on main

| PR / merged commit | Outcome and independent evidence |
| --- | --- |
| #217 / `4cd75602b5ff384d645d7f0ab6708d3cc96b2b84` | Routine private ingestion restored under existing authorized Azure environment; create-only, bounded, source-specific gates and unchanged public promotion boundary. [Run 46422488336](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46422488336): new NPPES weekly acquisition, 56,074 input rows, 13,674 organization observations, 21,380 taxonomy observations; archive SHA-256 and independent SQLite restore passed. 13 unrelated publisher checks failed; whole workflow not a pass. |
| #218 / `05f83e4776a8ced24ab286346062fb2de2b26c05` | [Run 46422809099](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46422809099): historical four-file gap closed, 22,351,259 bytes, 71,270 nursing organization and 40,709 enrollment corroboration observations independently restored. Prior 212 payloads not redundantly transferred. |
| #219 / `b2a8f61e013e31a86417ddc9f50453dddd1d0e52` | New NPPES receipt pinned; historical 216 plus two new files = 218. [Metadata inventory pass](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46423842532). |
| #220 / `955eb3f868e1a0576cb7bbb597640c07f3e9e778` | [IRS acquisition and independent recovery](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46424938369): 1,984,891 input rows across four official regional files; 65,588 qualified organizational observations; 11,090,675 archived bytes; no individual names, contacts, full addresses or inferred facility ownership retained. |
| #221 / `2c826732b6bf0e23371f2567333cdcccae165d42` | Pin IRS archive; [220-file consolidated metadata inventory PASS](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46426046823). The metadata audit itself did not recalculate payload digests; all 220 have checksum evidence across historical readback, incremental readback and new independent acquisition recovery. |
| #222 / `27a0bdb697ec7d260eb34d69ced592b9661670c9` | [Actual weekly refresh](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46426392709): CMS dialysis metadata HTTP 403 at publisher; further same-host checks deferred, independent lanes continue, no repeat NPPES acquisition, IRS metadata unchanged. No new public row publication or pointer movement. Entire run appropriately failed due to access denial. |

Current inventory: 59 publisher releases; 118,001,254 source observations; 220 payloads; 10,945,060,452 bytes. New observations 79,262; source release count +2. Original register: 47 private archive-backed entries, 128 without pinned projections, 1 aggregate-screening-only; 119 of the original entries are discovery-only. Four additional official EPA candidates in the supplemental discovery queue FS-177–180; no acquired rows or archive claims. Six already-qualified national additions remain separate.

## Application and release acceptance

Latest verified pre-responsive production revision `2c826732b6bf0e23371f2567333cdcccae165d42`: [Pages deployment](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46426044907), [source-register verification](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46426047127), [live browser verification](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46426046918). Automated 248 screenshots, ordinary/UTM and warm-cache checks, loaded asset hashes. Direct inspection of representative source-register screenshots at 390/768/1024/1440 identified narrow-column word fragmentation and absent mobile scroll guidance.

PR #223 candidate `bec9ee4e4fd1595eb8e250e0f0aa61ce7cf90127`: targeted source register width and scroll hint, desktop layout unchanged. Initial asset-stamp failure corrected in this revision; all four candidate-width screenshots inspected from prior run 46426943347 artifact 15380963157 (same JS/CSS bytes as corrected candidate). General verification now passes, remaining candidate checks/deployment/live visual review must be checked against latest evidence. Do not report production acceptance until confirmed. No unrelated UI change.

## Continuation and classifications

| Phase | Status | Remaining |
| --- | --- | --- |
| A immediate corrective actions | PARTIAL | Azure routine acquisition/recovery and evidence reconciliation COMPLETE for tested sources. CMS tested runtime metadata access BLOCKED (HTTP 403); determine lawful publisher-supported alternatives. Actual scheduled, not push-triggered, weekly run still to verify. Resolve outstanding PRs. |
| B national acquisition / qualification | PARTIAL | Continue acquiring independent official sources, especially HRSA, VA, FDA, EPA, SEC, procurement, property/infrastructure; review remaining 128 original entries without pinned projections. Source-specific privacy/reuse and semantic gates. FS-177–180 documented discovery only; acquisition NOT STARTED. |
| C identity, linkage, field intelligence | PARTIAL | Build verified organization/site/campus/building/owner/operating relationships with non-inferred evidence. No new facility links established by IRS or weekly NPPES. Field utilization and provenance remain incomplete. |
| D integrated application | PARTIAL | Complete usable dossier, service/market/environmental/compliance/procurement workflows only from qualified public data. Preserve approved layout and check actual live behavior before acceptance. |
| E state/local expansion | PARTIAL | Complete jurisdiction/source discovery and reusable adapters, priority official licensing, equipment, inspection, building and property sources. Current queue does not establish full coverage. |
| F final verification and operational completion | PARTIAL | No global completion until all defined program criteria independently verified. Weekly scheduler, source-specific refresh, publication/reuse boundaries and live visual acceptance remain open. |

Outstanding older PRs: #215 EPA 2019 water-intensity aggregate candidate (publisher value comparison passed; exact source byte retention and commercial/public reuse review pending); #126 IRF and #127 HAI publisher metadata access HTTP 403 on 2026-11-28 (preserve source-specific code and evidence; no fabricated qualification); #1 old UI foundation draft (compare with production and resolve, do not blindly merge or close). The owner has not approved a new visual baseline. Avoid re-running completed bulk archive transfers or identical discovery. Check current main/PR/workflow evidence at each execution start. Use existing single hourly FacilitySignal custodian, not a new competing scheduler. Prioritize execution 60% acquisition/qualification, 25% semantic/linkage, 15% application.

No private credentials or restricted row data published; no new storage infrastructure, deletion, overwrites, or TowerSignal changes. No claim of uninterrupted work between cycles.

## PR #223 post-deployment acceptance (2026-11-30)

Main `6478c933a5a68c087b73489204a2e601d12edafc`; [Pages deployment](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46428675525), [ordinary live visual workflow](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46428676820), [source-register checks](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46428677148), general, profile and historical-capacity workflows all passed. Downloaded actual live artifact 15384161112: 36/36 screenshot PNGs exactly byte-identical to candidate artifact 15384210156; directly inspected FS-004 screenshots at 390, 768, 1024 and 1440 px. Narrow tables retain scroll guidance and readable column headers, desktop retained. Mobile intentionally uses horizontal table scroll; this is not a claim of full application completion. Preserve PR223 assets. PR224 branch reconciled against current main and requalified as the exact combined candidate.


## Subsequent actual acquisitions and recovery (November 30)

PRs #225–230: HRSA 16,646 qualified fixed-site observations and 2026/2025 IRS filing-index projections (12,953 and 19,463), independently recovered; 226-file consolidated metadata audit 46438700071 PASS. Main bac2d1ee1bff9f5c66293d70f7bdb6d05fe5f231: general, Pages, broad live and source-register workflows passed; 44 source-register screenshots identical between candidate and live, inspected at all four widths.

- #231 SAMHSA official directory attempt: four parser tests passed; publisher HTTP 403, no retained rows, second same-host request deferred. Draft preserved.
- #235 Census pilot 46441979364 (153 attempted, 119 corroborated exact range candidates); full eligible cohort 46442998008 independently restored 5,202 derived outcomes: 3,659 corroborated county/tract candidates, 1,543 unresolved. No property identity or coordinates.
- #232/#233/#236 FEMA: corrected absent drought building-loss field after live schema test; isolated 350-row query HTTP 404 (count/IDs/single row passed), qualified 75-row page. Actual archive 46443435926 independently restored all 3,232 county records, December 2025 edition, 68 selected fields and 18 hazards. No facility attribution.
- This ledger candidate includes 230 payloads, 63 publisher releases, 118,053,548 source observations and 28,722 separately counted derived candidates. Both new source-specific checksum recoveries PASS; new consolidated metadata audit and live source-register acceptance still pending. Prior 226-file audit is verified, not a new full checksum pass.

Overall program remains PARTIAL. Next qualified work: privately reconcile candidate county FIPS against FEMA release membership without property-risk attribution; independently verify aggregate join/unresolved counts, preserve public reuse boundary. Continue unblocked national sources and lawful alternatives to denied CMS/SAMHSA routes. No new infrastructure or TowerSignal changes.


### Verified acquisition and relationship continuation

- PR #237 live release and 230-file consolidated metadata inventory passed (46444807072); prior exact readbacks remain separately evidenced.
- PR #238 recovered both county projections, reconciled 5,202 hospital outcomes: 3,639 exact candidate county-code memberships present in FEMA, 20 absent and 1,543 unresolved; no property risk or facility location inference, no retained provider join rows (46446251036).
- PR #239 recovered 420 selected FRS registry observations, 421 exact institutional text candidate pairs and 715 registry/program acronym pairs (46447136897). Candidate pairs are not confirmed property links.
- PR #240 recovered complete October 2026 new-prime-contract agency cohorts: VA 4,325 and HHS 161 (46447704369). Award observations are not transactions, active opportunities or site attribution.
- PR #241 Texas elevator actual archive stopped at unexpected response media type (46448560240); no qualified receipt or source count. Preserve failure and investigate official export response without relaxing validation indiscriminately.
- This batch pins six new independently recovered payloads: 236 total, 66 publisher releases, 118,058,454 source observations, 28,722 separate derived candidates. New consolidated inventory and live source-register visual acceptance remain mandatory. No new public row promotion.

### Six independently recovered source projections — November 30

236-file metadata audit 46450166500 PASS without payload digest recomputation. HRSA awarded/active program cohorts (70,012/17,854 source observations, 136/30 exact institutional text candidate pairs), EPA RCRA/NPDES program keys (118/12, 705/34 historical table-year count rows), Minnesota boiler/elevator registry candidates (11/6), independently recovered in 46455665592, 46455730259 and 46456660211. No confirmed provider/property links, financial attribution, or repeat transfer. Candidate pins 248 payloads, 72 publisher releases, 118146467 observations and 10971634230 bytes. Consolidated audit and live visual acceptance pending. Prior aggregate grains preserved; no public row promotion.


### Cross-source reconciliation and EPA water benchmark (November 30)

- PR #251's consolidated metadata inventory 46485959110 passed for 248 files; no new full checksum recomputation. Live visual, Pages and source-register workflows passed on f9234bf851175b5d117a03282080a9cd6526efc0.
- PR #254 / 2f11dc1cb15a63b8b36ddd8eac257a9f14acd38a: actual Azure recovery run 46495231030 verified 14 payload SHA-256s, 736 candidate pairs, 522 exact provider directory keys, 82 multi-edition directory keys. No canonical merges, property/equipment/recipient confirmation, new publisher observations or public promotion. Durable aggregate evidence: research/cross_source_candidate_evidence_20261130.json.
- PR #215 / 691276ae4ff3688d7808c982b05ffc4d420724bd: exact publisher PDF qualification run 46496284883 and production archive/recovery run 46496459256 passed. Three historical EPA property-type aggregate rows, 11,048 archived payload bytes. No site-level data or public promotion. Source receipt pinned separately from original 176 register identities. Current 250-file consolidated metadata audit is pending; every pinned file has checksum evidence across historical and incremental reads/recoveries. 72 publisher releases and 118,146,467 publisher observations remain unchanged; 9 separate aggregate evidence releases.
- Remaining blockers: CMS publisher 403 (IRF/HAI); SAMHSA publisher 403; Texas documented 19 fields vs actual 20, field mapping unproven; HRSA awarded-grant exact-edition HEAD drift, no financial projection. Scheduled weekly execution remains unobserved. Overall mandate PARTIAL; no application UI change in #254/#215.


### National property and occupational acquisition continuation

- #258 / 6cc36a4f1909223dffaa1a3535d9d132ab5d3175: real USGS FCode 80012 acquisition and independent Azure recovery PASS 46500772756 / job 142137969535. 6,550 screened, 974 retained source-native features, 974 candidate pairs, 971 distinct provider-directory records. No geometry or raw name/address retention; no confirmed buildings, campuses, property, compliance or public promotion. This candidate pins the two independently recovered files. Prior 250-file consolidated metadata inventory PASS 46497301639; new 252-file metadata reconciliation pending.
- #259 / e131ca3bffd6bf7ce8a58e1be86e3ab9e8156e51: OSHA CY2025 Form 300A aggregate fixture verification passed; actual acquisition 46501250091 returned HTTP 403. No rows or archive receipt. Source status explicitly blocked; no workaround or re-request without authorized access. Other lanes continued.
- Full mandate remains PARTIAL. Existing seven-source private lookup remains verified; extend it to the new USGS edition and institutional/geographic evidence. IHS December 2024 public view count/schema qualification exists independently, 1,107 features, no rows acquired or archive claim.


### USGS acceptance, unified dossier and ICIS-Air continuation

- PR #260 / cbabcd9fbe4b3189706b12cb1e1b14bd59423821: 252-file consolidated metadata audit PASS 46501973047 / job 142142344932; no fresh full payload hash recomputation. Pages, general, broad live and source-register live gates passed; FS-019 actual live screenshots inspected at 390/768/1024/1440 (artifact 15419991591).
- PR #261 / 73248b6054cc32f8d66785ff16b25f5eeeb7cd10: actual private dossier qualification 46502498399 / job 142144059417 PASS, 48,004 directory records, 101,534 institutional observations, 1,710 candidate observations across eight editions, 5,202 geography outcomes, 22 checksum files; no property merges, risk attribution or publication. Durable aggregate proof in research/unified_private_facility_dossier_20261130.json.
- PR #263 / 4e342cc305d9bf469e99924bae00b068b5d3e699: actual ICIS-Air ZIP acquisition and independent Azure recovery PASS 46504422092 / job 142150851697; 93 program keys, 93 candidate pairs, 90 distinct directory keys and 487 historical table/year-or-state counts. This candidate pins two recovered payloads and extends the private dossier to the ninth edition; expanded qualification and 254-file consolidated audit pending. No current compliance, confirmed physical property, or public row promotion.
- PR #262 / 0c249908c01c7775cfda88435f8433935a615d05: EPA historical water-use reference candidate passed all four gates and candidate screenshots reviewed at four widths; merged, deployed acceptance pending. Separate source facts, no facility usage estimates.
- Overall mandate PARTIAL: OSHA 403, CMS/SAMHSA access, Texas field discrepancy, HRSA exact edition drift, unresolved identities, remaining source acquisition, all-jurisdiction coverage and observed scheduled refresh remain outstanding. Continue authorized independent lanes without bypassing access restrictions.

### CDC aggregate acquisition and consolidated verification

- PR #267 merged af5494c761df5b93aaaf4b477ef767fea3c0876a after actual 46527712750 / job 142233092845 PASS and regression 46527712772 PASS. Nine exact CDC 2024 XLSX files (1,968,266 bytes), 207 sheets, 10,185 nonempty worksheet rows including notes and headers; no retained source values. Exact publisher SHA-512, ZIP CRC, actual SHA-256 and per-sheet profiles pinned separately. One contents sheet reports 16,384 columns but only 39 populated cells; seven IRF formula cells require separate semantic review. CDC SIR/SUR aggregate context is not provider-grain CMS data or installed equipment. No state ranking. Source-specific public-domain catalog evidence; no app pack or Azure addition.
- 254-file consolidated audit 46506557351 / job 142158513130 PASS, 118,147,534 source observations, 10,971,853,547 bytes, 74 publisher releases; no pointer change, writes or new full checksum computation. Nine-edition dossier verification 46506557373 PASS. First scheduled weekly invocation still not observed in queried history. PRs #126 and #127 retained as drafts after independently confirming publisher HTTP 403 in actual logs; no retries. Overall mandate PARTIAL.

### Actual scheduled refresh, shared editions and North Carolina CON — December 1 UTC

- First actual GitHub schedule 46542759980 / job 142285709728 observed. CMS HTTP 403; overall refresh partial/blocked. Retained-denial follow-up 46546971720 did not retry the denied route. Independent monitoring identified changed EPA and Minnesota editions.
- #272 66ebfff3e0c72b69012fa74511e19e01768b77be: two Minnesota editions, 171,503 boiler and 51,950 elevator source rows, independently restored in 46553858720 / 142323921355; both prior institutional candidate receipts matched and were reused.
- #274 f372b2b71e909d212335bdb2844fa98e63753ed3: EPA FRS, RCRA and NPDES all PASS in 46554531727 / 142326225001; 10,150,167 / 4,349,279 / 7,121,281 source rows screened. Existing institutional candidate receipts exact and reused. Shared-archive counts overlap prior editions; no new institutional matches or duplicate projections.
- #273 0c8b94f3ba68502918f50e95b1f4ac6a19748ef1: NC CON decision projection 46554166355 / 142324969081 PASS: 121 January–October source decisions (83 conditional approvals, 38 denials), 142 explicit topic mentions, 113 distinct source FID literals. No confirmed installation, property, procurement or current project status. No public row promotion.
- #268 2bf022805d37772587a470d2bccfdf1e4cc8fc6e pins CDC structural qualification and previous consolidated audit; CDC is not a row archive.
- New candidate inventory pins 266 payloads, 75 publisher releases, 118,147,655 publisher/supplemental observations, 14 aggregate editions, 62,631,794 screened source rows across overlapping aggregate editions, 10,971,944,523 bytes. Exact proof file research/shared_edition_and_nc_con_recovery_receipts_20261201.json. New consolidated live metadata audit and visual acceptance pending. Overall mandate PARTIAL; remaining jurisdictional acquisition, source access, identity and commercial integration not complete.

### 266-file acceptance, edition-aware monitor and Florida access outcome

- #277 main 023ae8c372661041a7e0ed0619049bed8e994a1e: actual 46556015114 / 142331293300 consolidated metadata audit PASS, no writes or pointer movement; 46556015057 general, 46556012827 Pages, 46556015092 broad live visual and 46556015097 source register PASS. 92 screenshots in inspected candidate artifact 15443027848, main candidate 15443486833 and live 15442658516 are all byte-identical; affected entries inspected at all four required widths. No layout modification.
- #276 c8ebf46ef74586507d6d5b95628bbb6473953c32: actual edition-aware monitor 46556744436 / 142333805626 verified five historical pins without re-querying obsolete versions, new EPA/MN editions metadata unchanged, NC exact HTML digest unchanged, USGS schema/membership unchanged. CMS retained HTTP 403 still prevents full weekly success; no retry or new acquisition; national/Pages pointers unchanged. This is monitoring, not automated acquisition of all source families.
- #279 6aa88f83c1c9ed202aceaa5a0ff451c46b881bd1: Florida DBPR elevator licensure reviewed positional schema and tests passed; actual trusted-main run 46557070171 / 142334796005 returned HTTP 403. No source rows, archive receipt or public promotion; no automatic retry. FS-113 is a separate unqualified source, defer same-host acquisition pending authorized access.
- Full mandate remains PARTIAL; publisher barriers and unqualified source families and application integration remain open.

- #278 1319c814829aa5f832641cfc5124ae6176fd5f3a: DOL inspection and violation bulk refresh actual 46556788418 / 142333941301 PASS; 5,214,213 inspection and 13,298,941 violation source rows screened; 63,817 sector 62 activity keys, 124,864 citation rows with exact activity-key matches. Prior aggregate edition retained, no row-level records or identifiers retained. 268 payload inventory candidate (10,971,989,758 bytes), 75 publisher editions, 118,147,655 retained source observations; 15 aggregate editions, 81,144,948 screened observations across overlapping editions. New consolidated metadata audit and live gates pending. Full mandate PARTIAL.
