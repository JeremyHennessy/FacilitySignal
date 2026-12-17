# Clinical and property route release recovery: exact public readback

December 17, 2026 UTC. Exact baseline main eeffe3b846d93abdf499d26bb8611025989f4524, #771 candidate 2cc9c9002f5f09d7ad3e4e1e8e9b836074a6e60e. No new release or data admission was triggered by this check.

- #769 guard [50140153775](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50140153775) qualified, then failed in prepare at the unchanged exact property oracle: the 17-property-group object unexpectedly held F0880. Deployment and live jobs skipped. This is distinct from #766's fiscal-region regression and #765's live survey timeout.
- #771 separates the property definition from broader issue research. Exact candidate product blob `59095aa580b22ecdb82c3e7b0f5967fa0404ed5a`, SHA-256 `69ec0d4bf1b1b31368381ba4a9461d1d41b457b642de1d028c1ae41d9b5449a2` independently checked. The immutable property oracle SHA-256 is `6d7b947a3131302fcc3895912e8274341bbfdf6878b9dc8b4097a318cb6d0227`. It received independently reconstructed expected source totals, not the candidate's mirrored index, and passed: 53 jurisdictions, 17 property groups, 69 distinct tags, 137,541 original exported positions. Independently replayed **all 24,413 F0880 rows** across 12,011 providers, 53 jurisdictions and dates 2018-01-04 through 2026-09-17. All 10 original columns and finding routes matched the exact independently hashed 415-shard CMS pack (619,069 original observations). Wrong topic/tag pair and a synthetic invalid public shard failed closed. No infection outcome, water-system deficiency, Legionella occurrence, compliance status or equipment installation inferred.
- #770 browser candidate [50143369054](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50143369054) at b7005e8ee38e65888ae82d61417c65112db0c6b4 passed. Its [1,905-file evidence ZIP](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50143369054/artifacts/17159616896) passed all CRCs and matched SHA-256 `6447dd6fec3d65c3d658537a03e01cfe873d58331ffcf1bc6a5c3ff6c08f7d8f`. The actual results verify both exact visible returns at 390/768/1024/1440/1920/2560/3440. Inspected actual 390 hospital and 1440 nursing screenshots; the restricted return appears alongside existing broader research links. Selected image digests are `3e0ed7e123d1a6671d886c6dbedd1f6f0cd22d5a302dbd2f93433ea49e0e6949` and `f39b2864e2e33e991d192bc2f673ae3102f53c07c0d2726c1302b1766caf425f`. Exact #771 incorporates this work but still needs its own guarded deployment and actual live checks. No need to advance or merge #770 independently.

## Reproduction

Use the exact public #765 archive 17150465168 (ZIP `05e63f9274683f75f9a8c2d98f43992ea469585e9983054ca8688e1fa5298189`, extracted tar `bca7099d97b8bfdc2b81f14f65ec9dbbbf9cc6e0570a2805f3a0b6cf606ea79f`), its `product/product.js` baseline (SHA-256 `53da047d54cb5b48f584cd46c02e16256ebaa23126c668d7ef047f9a233d6161`), and the #771 candidate JS and unmodified oracle:

```
node research/verify_clinical_property_scope_guard_readback_20261217.mjs RESTORED_ROOT candidate.js /tmp/expected.json RESTORED_ROOT/product/product.js
node scripts/check_system_research.mjs candidate.js RESTORED_ROOT/web /tmp/expected.json
```
Read-only public artifact; no current production writes, private admissions, external calls or permissions.
