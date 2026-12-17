# Saved-portfolio directory changes: exact independent readback

December 17, 2026 UTC. [Draft #772](https://github.com/JeremyHennessy/FacilitySignal/pull/772) head `118172023ebf1df28573fbfa7e348e5b152ea93f`; public candidate script SHA-256 `8641ae79581a1530bf324056142b00439aeace65c87580812c048ff19ff0e6d8`. No new data admission, archived edition lookup, private access or new live feature.

## Actual evidence and scope

The existing prepared public Pages data artifact 17150465168 ZIP SHA-256 `05e63f9274683f75f9a8c2d98f43992ea469585e9983054ca8688e1fa5298189` has one tar member; extraction passed CRC and the tar hash `bca7099d97b8bfdc2b81f14f65ec9dbbbf9cc6e0570a2805f3a0b6cf606ea79f`. The checker read only public-directory files. Raw manifest and all seven exact directory hashes matched the exact candidate pins. Ran real directory loading and comparison functions from the candidate JS under Node 24 with an archive-backed fetch. Checked 48,004 real source rows against the original parsed rows and generated 48,004 cases **per** exact match, same-label different edition, changed-label different edition, same-edition discrepancy, and wrong-jurisdiction no exact match. Prior saved labels/editions in these cases are synthetic testing inputs, not claims about historical provider names. Full restore:
- hospital: 5,435 rows, 2026-11-12; 856 leading-zero IDs.
- nursing: 14,686 rows, 2026-10-28; 1,708 leading-zero IDs.
- dialysis: 7,471 rows, 2026-10-28; 855 leading-zero IDs.
- home-health: 12,409 rows, 2026-10-21; 1,761 leading-zero IDs.
- hospice: 6,470 rows, 2026-11-20; 625 leading-zero IDs.
- rehabilitation: 1,222 rows, 2026-09-23; 190 leading-zero IDs.
- long-term-hospital: 311 rows, 2026-09-23; 50 leading-zero IDs.

All 6,045 leading-zero identifiers remained strings in the exported field. Five rows would collide with an earlier row under a category-free state/identifier key; the full-map exact replay never substituted one. For each category a single-byte perturbation to the pinned raw response was refused by the actual validation path, and the result map distinguished the unavailable directory from verified no match while another source still resolved. Simulated changed rows were not re-saved. Tested a real Arizona hospital CCN 030094 dossier and generated exact return fragment with comparison scope.

Reproduce: extract only `./web/public-directory` from the matching prepared public tar, fetch the exact candidate script, then run `node research/verify_saved_portfolio_directory_readback_20261217.mjs product.js web`. This is data/function-level verification, not the rendered candidate matrix. In ordinary live Chrome a retained Alaska nursing record opened and returned to portfolio; the loaded published script had suffix 53da047d54cb5b48 and did not include the review entry.

## Release gate

Standard verification [50161041750](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50161041750) passed on the candidate. [Browser candidate 50161041830](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50161041830) was still executing during this readback. #771 remains the active clinical/property recovery with its own lead. Leave main and production unchanged; reconcile exact concurrently approved release state and browser artifacts before merging or promoting this candidate.


## December 17, 22:23 UTC — Rendered mobile defect and isolated repair

[Original candidate 50161041830](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50161041830) passed seven widths and 3,770 layout assertions. Its artifact 17168601954, SHA-256 `41885cdf24568127fc3e3749a7d23d7c00e178ca7be62b3c7d27b41e60e1ae3a`, independently matched the digest and all 1,903 entries passed ZIP CRC. Visual inspection of `390-portfolio-directory-review.png` found the essential result was offscreen inside the six-column comparison despite its presence in the DOM; at 1440 the same result could be read. This reproduces a real defect in the draft, not a production incident. Original saved name and edition are synthetic controls; current directory source is genuine.

At `151aaa21982234e8be5586f10470a615a2e00e4b`, the exact comparison now renders as semantic provider cards with the conclusion above the compact source facts. The underlying identity match, confirmed vs unavailable distinctions, CSV bytes for the existing fixture, scoped dossier return and no-write behavior remain the same. Added browser checks for result coordinates and no horizontal overflow on both 390px and 1440px. Node syntax, Python compile and exact product asset parity passed. [Revised seven-width candidate 50172170520](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50172170520) is in progress. The approved client stylesheet pin remains unchanged.

At this checkpoint the canonical hosted Chrome page loaded `product.js?v=53da047d54cb5b48` and the existing portfolio opened; the draft entry was absent. #771 remains separately owned; this branch is not a delivery and no workflow was manually triggered. Inspect the revised exact candidate screenshots and compare publication lock before any merge.


## December 17, 22:51 UTC — Reuse the existing pinned styles

[Standard CI 50172170144](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50172170144) and [synthetic private fixture 50172170167](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50172170167) reject `151aaa21982234e8be5586f10470a615a2e00e4b` at the identical `Private view style pin requires requalification` assertion. Although the earlier client.css pin remained unchanged, the local private dossier separately pins **product.css**. Reproduced this specific rejection using the exact style guard and rejected CSS bytes. Do not change that pin, admission boundary, tests or runtime. No private source was opened and no candidate reached live.

`7970a1704091f7dbffcd31cb095961a7cc08b7d5` restores product.css byte-for-byte to the approved SHA-256 `aa856c3a096cb356dbc2640ad2cf4362f5f8d8d1f25f31a8c30a8802eee512` and renders the public cards using its existing dossier grid, panel, notice and facts classes. Exact style guard now accepts the restored bytes locally; Node syntax, Python compilation and app asset-stamp check pass. GitHub readback matches the approved style blob and public script suffix `ddfd3020cad16704`. [Standard CI 50177083170](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50177083170) and [seven-width candidate 50177083143](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50177083143) are separate gates. #771 remains a separate lead-owned recovery; no change to main or production.


### Exact recovery readback

[Standard verification 50177083170](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50177083170) passed on `7970a1704091f7dbffcd31cb095961a7cc08b7d5`, including all discovered Python tests and the previously failing shared-style fixture. Independently re-ran the published-directory checks on the revised script, pinning its SHA-256 `ddfd3020cad16704aae20ad4a123b19be03a48186e6139030a69a9f3cf5b1daf`: all 48,004 real source rows and five 48,004-case comparison controls matched, all seven altered shards were refused, all 6,045 leading-zero IDs remained strings, and the Arizona 030094 deep link and scoped return were preserved. No private archive or credentials were accessed. To reproduce use the existing checksum-verified public bundle and append the revised script SHA to the checker invocation. This is runtime/data verification; the public browser matrix [50177083143](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50177083143) is still running. No merge or deployment.


## December 17, 23:22 UTC — Corrected candidate rendered and qualified

Exact `7970a1704091f7dbffcd31cb095961a7cc08b7d5` [standard CI](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50177083170) completed with 1,690 tests reported, one skipped. [Candidate browser run](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50177083143) passed widths 390, 768, 1024, 1440, 1920, 2560 and 3440, with 3,770 layout checks plus ordinary and tracked-URL warm reloads against the local candidate. Artifact [17175371256](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50177083143/artifacts/17175371256) checksum `c6e4c09ac4623dbae1fb02dcb3c08c4075ea4ee2f9f8502d643e1d7b7e1d01e8` matched and all 1,903 entries passed CRC. The exact JS, original shared product CSS and original client CSS were all confirmed by browser asset hashes. Independently inspected both new captures. At 390px the verdict, exact provider ID and both saved/current source dates fit without sideways scrolling. At 1440px the result and all named fields are visible. Candidate fixture exercises scoped Back/Forward, exact dossier return, unchanged stored row, and raw textual export. Prior label and date remain a synthetic test control, not an historical provider claim.

Compared independently against existing same-base artifact 17156369116: of 1,900 shared PNGs, 1,837 were byte-identical. Nineteen expected changes were in portfolio views; the other 44 shared PNG differences were small pixel deltas (maximum channel delta 9). The only two new PNGs are the verified mobile and desktop review. The workflow’s hosted preview phase was skipped; the local warm checks are not public acceptance. A live cloud Chrome read showed the hosted portfolio still loads `product.js?v=53da047d54cb5b48` and does not show the new entry.

### Release dependency and offline non-interference

With exact main `eeffe3b846d93abdf499d26bb8611025989f4524`, #771 lead-owned candidate `2cc9c9002f5f09d7ad3e4e1e8e9b836074a6e60e`, and #772 `7970a1704091f7dbffcd31cb095961a7cc08b7d5`, locally composed the two independent code/test deltas without modifying any Git ref. JS and Python merged cleanly; HTML differed only by the derived script pin, so restamped. Combined script SHA-256 `6a69ce0413e628b92a5a3d52eb715bd18f16eda406ba53f6e43d998dd1090578`; private pinned stylesheet unchanged. Standard portfolio unit test passed on the dry run. Independently verified all 415 pinned nursing shards and 619,069 physical rows against restored approved public bytes. The unchanged authoritative property-export oracle then tested the combined runtime over 53 jurisdictions: 17 categories, 69 tags, all 137,541 exact original property export positions. The separate clinical F0880 count remained 24,413, not an infrastructure or water inference. This is a local integration check, **not** a combined branch, production change, or combined browser matrix.

Do not merge either candidate out of sequence. First reconcile the lead's recovery and full hosted acceptance of #771; then move #772 forward only from the actual new main, verify that exact candidate again and use the guarded deployment/readback. No source admission or site setting changes.
