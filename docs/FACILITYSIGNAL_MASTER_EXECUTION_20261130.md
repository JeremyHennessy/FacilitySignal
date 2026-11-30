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
