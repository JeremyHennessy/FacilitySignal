# Payment navigation: exact queue composition and corrected test scope

December 20, 2026 · 15:20 UTC cycle. [Corrected isolated candidate](https://github.com/JeremyHennessy/FacilitySignal/commit/9ca6d34de63b661d9340831fa9df6efd60f9bd69) follows the [initial exact branch](payment-evidence-integrated-qualification-candidate-20261220.md). Main `eeffe3b846d93abdf499d26bb8611025989f4524` remains unchanged.

An independent text-level replay found that the first packaged candidate changed an unrelated dialysis assertion's locator through a broad substitution, while leaving the intended payment locator in its short form. Same byte length masked the mistake; both syntax checks passed. Corrected only these two test lines: restored the already accepted dialysis setting exactly and scoped the explicit parent selector to the new payment test. The candidate product and HTML blobs are unchanged. Corrected Python SHA-256 `2eb2952e719c6cbc4aa555cf17c261bb2b8ef1d21e53e7e85837bd5b09b34d6a`.

## Nonoverlap evidence

Direct scope-limited reconstruction was compared against an independent native Git three-way file merge from exact main. All seven JS outputs and all seven corrected Python outputs matched **byte-for-byte** between those methods. Each simulated combined candidate also passed Node syntax, Python compilation and official asset restamping/check with that branch's own CSS; no stylesheet contents were merged or overwritten. These are local hypothetical combinations only, not sequence or release decisions:

- [#771](https://github.com/JeremyHennessy/FacilitySignal/pull/771) at `2cc9c9002f5f09d7ad3e4e1e8e9b836074a6e60e`.
- [#783](https://github.com/JeremyHennessy/FacilitySignal/pull/783) at `23bb1eafd6358883a71ca8a4acd1426b0e0f8c9f`.
- [#789](https://github.com/JeremyHennessy/FacilitySignal/pull/789) at `5a7fc12fd3d5b743d4329a5ef8b87e442f6123cf`.
- [#790](https://github.com/JeremyHennessy/FacilitySignal/pull/790) at `bb99e3137cc9018e531449507a812812e4d9e8a3`.
- [#791](https://github.com/JeremyHennessy/FacilitySignal/pull/791) at `3e1188a294a5afb14e8d38402bf7993586d9ae38`.
- [#792](https://github.com/JeremyHennessy/FacilitySignal/pull/792) at `b477c440b5576bf69182f79ee69079e8197a40e8`.
- [#793](https://github.com/JeremyHennessy/FacilitySignal/pull/793) at `430ab4acf235a0aa81be50ef648482eea5a6d872`.

The exact regeneration reuses the three reviewed payment transforms and the corrected [browser-harness transformation](payment-browser-acceptance-candidate-20261220.mjs). Existing unrelated controls and status assertions are preserved. The earlier mismatch was observed and fixed; do not infer from a clean textual merge alone that the intended diff has been applied.

## Remaining gate

No actual browser run against the corrected candidate, PR opening, protected qualification, main advance, deploy or source admission occurred. The separately reserved #771 read-only restored-runtime approval is still pending and unchanged. The exact corrected branch is ready for the existing authorized candidate qualification when available, then the full guarded release and actual desktop/mobile checks. No ref in the active PR queue was modified.
