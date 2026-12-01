# Greenfield FacilitySignal product frontend — 2026-12-01

Owner's actual concern: the live application remains visually unchanged. The completed chain-to-portfolio release #314 is a bounded feature, not the requested replacement. Production baseline 709404ae618e4d57f97cf2bd6e324ddc83a34c4e; preserve all legacy application assets, deep links, source locks, qualification and public/private separation. This branch builds an independent frontend under product/ rather than restyling index.html or web/pages.js. No production promotion until full feature migration, source parity, candidate visual review, owner direction and mandatory live acceptance.

New product structure: Landscape (national geographic exploration and category distribution), Discover (exact provider search), Organizations (reported nursing chain membership and member research), Portfolio (browser-local saved records and comparison), Evidence (qualified source editions and public aggregate research). Facility dossier is an exact-record workspace. New visual system: horizontal product navigation, atlas-first landscape, differentiated research sections, responsive tables and explicit missingness. Only existing publicly qualified pinned packs are loaded; no private archive exposure. Saved portfolio schema retained for continuity. No new paid infrastructure.

Initial implementation is NOT the complete redesign. Outstanding parity includes specialized advanced filters, historical HCRIS profiles/financial research, citation history, certification, dialysis and home-health service workflows, procurement, county hazard reference, industry workflows, legacy deep-link compatibility, source refresh, candidate visual inspection and complete production regression. Do not deploy or merge as a complete product. Tests run against real pinned public packs at four widths.

## Second independent frontend slice

Adds source-specific combined search, numeric capacity bounds and sorting, institutional yes/no evidence and nursing historical fire-row filtering. Exact source pins and missingness rules match accepted legacy qualifications. Hospital/SNF FY2024 available-bed reports and nursing fire source-group evidence are now attached to exact provider dossiers; fiscal periods and report identifiers remain distinct. No public permission or archive changes. Earlier candidate d6dad8b743b75f93f136ef2785eea4975fa31d5c passed run 46662602435 and checksum-verified artifact 15495291917; actual landscape screenshots reviewed at 390, 768, 1024, 1440 widths. This second candidate is not yet qualified. Compact atlas entry and mobile metric layout refine the independent frontend only. No existing production app changes.

## Isolated preview release gate

The owner wants visible UI changes. The new frontend can be published as an explicitly labeled, separately addressed `/product/` development preview on existing Pages, without replacing the ordinary root URL, existing features or public assets. This is not a completed application replacement. Version CSS/JS, verify exact HTML and browser-loaded asset bytes on the ordinary and ChatGPT UTM URLs and warm reload, and independently inspect real candidate and live screenshots. Add direct link to current full workspace. No new dataset or storage exposure. Strengthened actual numerical fire/cost-report fixture checks, rather than only heading visibility. Root index.html and legacy web/ are unchanged. Full functionality migration remains required before promoting the default application.


## Verified independent public preview checkpoint — 2026-12-01

**Scope: qualified development preview, not owner approval or default replacement.**

- Published at https://jeremyhennessy.github.io/FacilitySignal/product/ through PR #318; tested candidate `eba70e5225891a4e339aa7d4958d68a8cc73a36c`; deployed merge `3868f55f93f900eb06e0829e09f1f97e66f00378`. Previous root baseline `709404ae618e4d57f97cf2bd6e324ddc83a34c4e` remains unchanged in application files and data packs.
- Candidate run [46663970216](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46663970216) PASS. Artifact 15495172898 SHA-256 `f77af91ccc4291442bcf819ac882db74301d97bfced227369ddadfda044cbb3e`.
- Main verification [46664445576](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46664445576) PASS; Pages [46664442848](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46664442848) PASS; actual live browser [46664446020](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/46664446020) PASS.
- Live artifact 15496128231, independently downloaded and SHA-256 checked: `715527629ae2a289f5fa67c808ff270068728e1cf7d1dc47f3b5c7903c6f4358`. Browser report records ordinary and ChatGPT UTM URLs, warm reloads and exact asset hashes:
  - HTML `2f4a7e0a39a087abadf10823feec35be1cfe6c34c6d2c16ef9825631e3591a79`
  - CSS `f7f967602f303c140d52d9de4e9cdda42e5aa28e78cab2f98c975af1ac478f18`
  - JS `653d84676ad7112e6de2b78fc0da90b2ec842b4fd73300df305ce443acd8724d`
- Candidate and actual live images compared at 390, 768, 1024, 1440 px for nine screens. 34/36 pixel-identical; remaining 1440 advanced evidence and 390 evidence images differ by 12 and 13 pixels respectively. Actual live landscape screenshots reviewed; candidate landscape/atlas, advanced evidence and historical dossier visually reviewed at all widths. No claim of universal usability or accessibility certification.
- Current preview includes atlas, directory, applicable capacity filtering, institutional yes/no, historic fire groups, exact provider profiles, qualified FY2024 cost-report fields, reported chain groups, local portfolio and comparison, aggregate source evidence. The root remains the full existing workspace. Outstanding functional parity and mandatory release qualification remain; preserve this tested checkpoint, do not represent the preview as completion of the full national intelligence mandate.

## Next migration: portfolio and health citation evidence

Exact already-published health aggregate: October 28, 2026, 418,682 historical source rows in 14,624 distinct CCN/state groups; all keys match the pinned 14,686-record nursing directory. Git blob `c33df262c92f4fa673a90ddde6bc6df0e3fdfa73`; SHA-256 `34d86813b4abc6bc6453dbb1cbacec847a0d1d330e0a5de1e622b39f7f4e2707`. No row or source changes. Adds independent health filtering and dossier panel, combined health/fire search, scoped evidence report with separate source-specific capacity and historical citation totals, CSV evidence and comparison. Explicitly separate missing group, source unavailable, unresolved provider, not applicable and reported count. Candidate requires actual browser verification and screenshot review before preview promotion. Existing root and approved preview styling remain unchanged.


## Verified preview portfolio and nursing health migration — 2026-12-01

**Scope: verified development preview increment, not default application replacement or owner approval.**

- PR #319; qualified candidate `77e5b77f4a1c53a0315f45e26119c5318486ab70`; deployed merge `7e72363750143a00a08fc946ae77a8977b0b764b`; candidate run 46665500708 passed; candidate artifact 15496617433 independently SHA-256 verified (`e47bfddb0f62838f6135d55ada3f6e25361dd05a7308655b4e565d7637fb214c`). Portfolio and comparison screenshots reviewed at all four viewport widths. Existing landscape, atlas and directory images matched the previous live preview.
- Main verification 46665983163 PASS, Pages 46665980779 PASS, actual ordinary/UTM browser verification 46665983087 PASS, including warm reloads. Live artifact 15495599469 SHA-256 independently verified (`0c9f8d1bc4f6a5180fa65248a1bdd37cb3e84d0c675da5f6d2013b734873a649`). Browser asset hashes: HTML `6f94e8a8dfdfc9792558710f88fdbfc45a06cf9480fe0c4e2bed25eb6b725562`; CSS `f7f967602f303c140d52d9de4e9cdda42e5aa28e78cab2f98c975af1ac478f18`; JS `d3ff1037be8d42a2ba473c1659931f74d21954217a3a4e5f47fc28bc719a78e6`.
- 39/40 live images pixel-identical to candidate; 390px evidence image differs by 13 pixels. Actual live portfolio report visually reviewed across four widths. Exact test fixture: 40 saved Arizona nursing source records, 5,279 reported certified beds, 40 matched health groups with 676 historical citation source rows, 37 matched fire groups with 199 historical citation source rows, three missing fire groups. CSV matched actual records. Historical counts are not current violations or property findings. Missing is not zero.
- Nursing health source: 418,682 historical citation source rows in 14,624 groups; fire source: 200,387 rows in 13,909 groups. Existing published data reused, not newly ingested. CSS, root workspace and source data unchanged. Remaining specialized workflow migration and default replacement not complete.
