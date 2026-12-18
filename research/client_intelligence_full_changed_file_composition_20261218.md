# Offline composition of all 14 changed files in the current candidate queue

December 18, 2026 UTC. This advances a real integration check, not a release. Main `eeffe3b846d93abdf499d26bb8611025989f4524`. Lead owns #771; no main, release override, source-admission, CI permission, Azure, or PR branch changes. Exact #781 standard workflow [50375952211](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50375952211) passed; [candidate Chromium 50375952182](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50375952182) was still running.

## Independent exact reconstruction

The [previous shared-file check](nursing_penalty_chronology_queue_composition_20261218.md) covered JavaScript and the browser test only. Here every touched path from these **exact** tips was read against its own exact PR parent, every original line hunk reconstructed the full corresponding GitHub head byte for byte (45 file patches and 93 hunks), and the 14 unique changed paths were composed offline. This covers workflow, tests, HTML/CSS, JS, and all supporting evidence additions in this queue, not every existing unchanged project file, or every other open PR.

- [#771](https://github.com/JeremyHennessy/FacilitySignal/pull/771) `2cc9c9002f5f09d7ad3e4e1e8e9b836074a6e60e`
- [#772](https://github.com/JeremyHennessy/FacilitySignal/pull/772) `7970a1704091f7dbffcd31cb095961a7cc08b7d5`
- [#773](https://github.com/JeremyHennessy/FacilitySignal/pull/773) `29ea8ffcceac4b028c7703b5267ca1beceaee3a6`
- [#774](https://github.com/JeremyHennessy/FacilitySignal/pull/774) `58c1fe1837b9c63157b71de65462b76d57424950`
- [#775](https://github.com/JeremyHennessy/FacilitySignal/pull/775) `fd36fddfca93a93ace0f074e5614f3b0b606f864`
- [#776](https://github.com/JeremyHennessy/FacilitySignal/pull/776) `d6098c342710300c6250195b2b7e6a802579781c`
- [#777](https://github.com/JeremyHennessy/FacilitySignal/pull/777) `1f0e850450ca9e1f35b73b87a5e96a47721c749d`
- [#778](https://github.com/JeremyHennessy/FacilitySignal/pull/778) `b602fbdb3b22bcb78d450e68da72967b210384c9`
- [#779](https://github.com/JeremyHennessy/FacilitySignal/pull/779) `a23a2866bd30f1fb0e3fcf240cfd06402c8733a1`
- [#780](https://github.com/JeremyHennessy/FacilitySignal/pull/780) `58d30ec3282338cd980feea684a68fef92035576`
- [#781](https://github.com/JeremyHennessy/FacilitySignal/pull/781) `d7308539b2631e15d20a64dbf043eb77fa3a3682`

Two contexts need explicit treatment:
1. #776 and #777 both insert a named Python helper at main-base line 197. The replay retains each once in PR order, consistent with the earlier compatibility check.
2. #773 and #779 both replace the same original workflow timeout. #773 uses 50 minutes on a pull request and #779 uses 48, with **40 in both proposals for all other events**. They cannot both apply verbatim. The offline replay keeps #773’s exact 50-minute candidate branch and verified that stripping the candidate-only expression and its comments restores the byte-identical original workflow. Nothing in the guarded/production path was relaxed or modified; the actual integration decision remains with the release owner. #779's tested per-PR branch remains unchanged.

Each authored HTML diff was independently verified as stamp-only. The composed HTML was regenerated and verified with the original stamper, rather than choosing any one stale versioned URL. [Independent composition verifier](verify-client-intelligence-full-queue-20261218.cjs) accepts pinned parent/head blobs and exact GitHub patch text in one JSON manifest, preserves the two declared exceptions and fails on other overlaps or reconstruction differences. It does not create a branch or invoke any workflow.

## Result

Node syntax passed for the product JS and all affected JS test/proof files; Python compile passed for every affected Python script; unchanged exact asset stamping passed. Replayed the [accepted national pack](nursing_penalty_visible_action_national_replay_20261218.md) against the composed JS: all 415 shard identities, 15,007 penalty records, 30,014 date-context actions, 90,042 chronology actions/returns, 60,028 wrong-axis or mode refusals, and 30,014 wrong-date-link refusals passed. Independently verified the three new display labels and all nine original date-axis keys. The oldest page-18 witness still resolves. No new source data or source rights were assumed.

- Composed JS: `673748581595b8d3214aa2cb52093c07a7857a75db8163bba0c22c0e4cb3f6eb`
- Composed HTML: `f61559d5b321af3c60d4ad22c66d128b84d89430b89fafd343bf11a59a69f0ed`
- Composed client CSS: `11e286a32da32e66ceefeafd4c5a99d626e1aae25c2a810d57ba4a52ae2ed7ad`
- Composed browser-test Python: `ca9258a04c49d529b9d35693b7190c20395caf3d5d36c8713075f36289afb912`
- Offline workflow: `750c6f02cc2e38f416003f98ec05db7e3ce5ac7d6dccfd3525403567034758b7`

The actual live public page still served JS `53da047d54cb5b48`, CSS `5fd3b54cd3187902`. The read-only replay has no hosted Chromium result for the composed tree, no production publication, and no authority to advance main while #771 remains reserved. Use exact candidate browser and then guarded release acceptance before any shipped claim.
