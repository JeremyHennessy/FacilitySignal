# Live payment baseline and native replay receipt

**Phase:** exact source/browser baseline and candidate replay. No deployment, qualification admission, or change to existing release gate. Evidence preparation remains isolated from `main`. Current checked main `eeffe3b846d93abdf499d26bb8611025989f4524`. Candidate [source replay and in-memory patch](payment-evidence-exact-link-source-replay-20261220.md) is pinned at `a27a0d39325dc0159166992735f81f841a94a51d`.

## Actual browser baseline, not candidate

[Ordinary live Illinois payment page](https://jeremyhennessy.github.io/FacilitySignal/product/#hospital-payment?kind=payment-mspb-hospital&state=IL) opened in actual Chrome at viewport 1363×936. The served page referenced `product.js?v=53da047d54cb5b48`; this receipt does not infer a Git SHA from that suffix. The page reported 172 matching rows. Opened the visible **View payment source row 1097** control: it showed Alton Memorial Hospital, provider 140002 / Illinois, reported MSPB-1 score 0.93 for 01/01/2024–12/31/2024, an exact state reference and no exact national measure/period reference. No portable exact-payment evidence link existed in the opened detail. The browser logged four metadata-to-extension errors, not a visible research-render refusal.

Clicked the live **Export matching payment source records** control. Read the downloaded CSV, SHA-256 `b77787628f09c729a7a8a0c1e4b56c5c69b906517c5c0dfba878aee4789ca248`: all 172 publisher ordinals and all original CMS values exactly match the pinned public IL shard, in order. The live CSV has 18 columns and no portable exact evidence URL. This closes the actual-browser reproduction of the problem and proves the preview should keep those 18 positions/literals intact.

## Candidate rehearsal using native runtime and exact bytes

Native Node v24.24.0 ran the exact committed patch and replay, no shims for Node URL/URLSearchParams, against independently SHA-256 verified public source bytes (payment manifest, six data shards, hospital directory and its manifest). Exact starting JS SHA-256 `2c446efd05f13f4fb0b66effa128c4ecce708640d31909054f733aa45d7bf15e`. Passed 12,892 assertions, 3,210 source rows, six exact detail scenarios, and the intact 172-row ordinary Illinois export. Includes wrong identity scope, ordinal, edition, or source digest refusal; matched-only facility links; clean export URL; original source field positions; and unlinked unmatched/aggregate/CCN-only controls. This is native JavaScript with a simulated DOM, not a rendered candidate. The qualified browser baseline used the ordinary live release, not local candidate bytes.

Next remaining check is rendered candidate at the required seven widths plus broader regression gates, with a supported candidate sandbox or guarded workflow approval. No browser mobile pass, live candidate links, new private financial data, or actual release is claimed.
