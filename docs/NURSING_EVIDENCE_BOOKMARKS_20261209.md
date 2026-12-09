# Browser-local exact nursing evidence bookmarks — isolated qualification

The canonical nursing history and two-finding comparison already expose reproducible links and exact CSVs. The missing return journey was a local reading list: the ordinary portfolio saved providers, not individual findings or comparisons.

- A confirmed exact finding or a valid exact same-tag pair can be saved explicitly in the user's browser. One bounded collection (60) stores only CCN, state, citation family, CMS edition, pack digest, row position(s) and tag. No copied findings, personal notes, accounts, Azure storage, sync, telemetry or new source requests are introduced.
- My portfolio → Saved nursing evidence is separate from saved facility counts, comparison eligibility and portfolio CSV. Provider filters remain intact when leaving and returning. Exact evidence reopens using the existing verified loader; changed edition or digest cannot silently rebind a bookmark, and a mismatched tag fails closed.
- Duplicate saves are idempotent. Stale but structurally valid entries stay removable. Corrupt storage is neither silently cleared nor promoted to verified evidence. Same-browser bookmarks do not establish current compliance, distinct inspections, issue persistence or property identity.
- Local `node research/check_nursing_evidence_bookmark_storage_20261209.mjs` passed 21 invalid pointer cases, six corrupt collection cases, capacity, duplicate, stale/no-rebind, removal and existing facility-store separation. Asset stamps, JS syntax and Python compilation pass.
- New 390/1440 real-UI steps in the existing canonical suite qualify saving, reopening, duplicate protection, reload/back, removal, mobile table scroll and byte-identical CSV from the reopened exact pair. Local Chromium wrapper has no browser binary, so that local full-browser attempt did not run; use the existing hosted browser suite. The current production guard may not be advanced or bypassed by this branch.

