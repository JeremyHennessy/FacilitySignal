# FacilitySignal #771: full failed-seal reconstruction and production-check A/B

2026-12-19 UTC. Reconciles exact main `eeffe3b846d93abdf499d26bb8611025989f4524`, reserved [#771](https://github.com/JeremyHennessy/FacilitySignal/pull/771) `2cc9c9002f5f09d7ad3e4e1e8e9b836074a6e60e`, the [original failed guarded run](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50140153775/job/154610544879), and [previous accepted Pages run](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50064772447). Additive to the [scoped national property and clinical replay](nursing_property_recovery_national_replay_20261219.md), not a rerun of production.

## Full file census

The failed prepare artifact 17160646528, SHA-256 `e24ca09a1c372bab9198ffd5c8f1e1fb3080f67fc312a9519b1646d005af9ccc`, contains the original 3,782-entry staged manifest. The prior public Pages artifact 17124439227 has ZIP SHA-256 `030147e45cca87e29433eb152a00f34afea6032ca6cd989256f8bebc62ed47aa`. The full tar has 3,783 regular files. Every one of the **3,773** failed-manifest files below web had identical size and SHA-256 in the prior Pages artifact. Six other files also matched. The only three manifest mismatches were checkout assets, all recovered exactly from the failed main commit:

| File | Bytes | SHA-256 confirmed against failed manifest |
|---|---:|---|
| product/index.html | 2550 | e241ab8e9856928de3ca5d5113908c8119e26f85d73ab1fc221aac97d2ab6e5c |
| product/client.css | 15191 | 8eacfd0feb7b38c5e776290322ef8d11f7b9f101294e627ae3d5a35280192844 |
| product/product.js | 986109 | 2c446efd05f13f4fb0b66effa128c4ecce708640d31909054f733aa45d7bf15e |

One prior-release-only generated file, regulatory-delivery.json, is outside the failed seal and was excluded. No sealed path was missing, no equal-size digest mismatch remained, and no candidate-provided seal was substituted. [Reproducible file census](verify_nursing_property_full_failed_seal_20261219.py) accepts the two immutable artifact ZIPs and the exact failed checkout as inputs. An optional fourth argument extracts only the 427 public inputs needed by the original guard. It does not extract private source archives or create a deployment.

## Execute the original failing guard, not just its JS child

On the 427 seal-matched public runtime inputs, ran exact `scripts/verify_property_topics.py <runtime>` from the #771 checkout with both JS variants and no `--source`. Its Git blob `a64966b64259294428ff7456f15d4aea4933db40`, the Node oracle `978ab78d44ebf2b36b4f163793c5529ba9fd6a5f` and authoritative utilization ledger `0e2b74eba5ca5c5ac95856def176bf4e6db5b10b` were each byte-identical on failed main and the reserved head. Python 3.12.16 and Node 24.24.0; the local launcher rejected Python socket operations and permitted only the expected Node subprocess. With the failed JS, exit 1 at the original `check_system_research.mjs:19` because the property map included `infection_control: [F0880]`. With exact #771 JS (SHA-256 `69ec0d4bf1b1b31368381ba4a9461d1d41b457b642de1d028c1ae41d9b5449a2`), exit 0, 137,541 export positions for 13,676 providers, 53 jurisdictions, 69 tags and 17 property groups; 14,526 prior and 17,581 expanded fiscal matches across 7,906 report keys. The successful JSON SHA-256 is `18d9d78ab3e52850905e85610dd5596dd07077ce8cf656f104d7e1e7713e1735`. It explicitly records `source_replayed: false`; the original publisher archive was neither obtained nor used.

This isolates the confirmed failure to the candidate script's property-map boundary on the exact relevant public data. The scoped clinical check remains separately recorded; this run did not re-authorize its source. Live browser on the canonical homepage still showed `product.js?v=53da047d54cb5b48` and `client.css?v=5fd3b54cd3187902`; it did not test a hosted #771 release. The protected workflow, restored deployment, actual new hosted views and any requirement for publisher archive qualification are unchanged. No Azure write, new CI invocation, PR mutation, main update or public delivery. Next release decision belongs to the existing reservation: validate exact restored candidate and guarded hosting separately before promotion.
