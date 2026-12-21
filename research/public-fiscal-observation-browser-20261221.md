# Browse exact dated regulatory observations inside a public fiscal comparison

Exact executable `d5c76203757ba0a406a2e59ce31c518e2cfec943`, previous review checkpoint `21c6be5a99836d2527af98bcad93530f61a4ff6c`. A reviewer can now choose any verified report in a public hospital or nursing comparison and inspect **all retained observations within that report’s exact fiscal dates**, without downloading a spreadsheet first. The scoped report and observation type controls preserve the selected period, distinguish hospital memos from tag rows and nursing health citations from fire/emergency citations, and show the exact ordinal and original evidence link. Ten records load per page. Browser Back restores the selected report, filter, page, and disclosure using that history entry only; no new share-link or CSV parameter is introduced.

The existing qualified source paths, report matching, absolute CSV links and original download schemas are unchanged. Unavailable, ambiguous, no-source, verified out-of-period, and no-match filter states remain distinct. Other compared providers are not substituted when a report cannot be verified. A memo is not a citation; a fiscal-date overlap does not establish current compliance, the number of unique inspections, historical affiliation, or expense attribution. The selector/readout uses only already-published data and performs no new source fetch of its own.

## Exact browser scope

- Seven widths, 390 through 3440 px, actual sandboxed Chrome. The hospital comparison showed one original memo in the first report and verified no dated evidence in the second; selecting tag rows returned an honest empty state.
- The nursing comparison showed 12 rows for AZ provider 035070 and one for 035083. Both pages of the first report and its four fire/emergency rows matched original pinned columns and ordinal references. The second retained its own independent boundary-day source row.
- Across 14 report-family/width journeys, compared original source positions, row types, displayed dates and tags, exact source URL parameters, native keyboard access, original exports, and restoration after following an exact row then pressing Back. Mobile/desktop injected partial and total source loss showed no substitute rows while retaining the existing verified export behavior.
- All four frontend Git blobs and bytes were checked, including candidate CSS/JS stamps. No CSS, source data, workflow, private archive or legacy path changed. Focused functional browser evidence only; full restored, guarded hosted, visual and legacy acceptance did not run.

## Release

Protected main `eeffe3b846d93abdf499d26bb8611025989f4524` and the existing reserved #771 restored admission remain unchanged. Four public assets were independently matched to currently served `316ab1db12b862553b6cd546ab78215c145f8eff`; the last fully accepted release remains `f4bc59c12181a548c30cb47f88a623b2c3e4ec36`. The integrated browser improvement is **not deployed**. Run `50140153775` did not deploy; reserved restored run `50148797391` remains skipped.

[Exact replay](../scripts/verify_public_fiscal_observation_browser_20261221.cjs) · [Structured receipt](public-fiscal-observation-browser-20261221.json)
