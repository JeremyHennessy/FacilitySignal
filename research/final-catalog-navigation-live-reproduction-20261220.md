# Live browser reproduction: final CMS catalog loses applied filters on dossier return

**Observed in the hosted application, not a release of the candidate.** Desktop Chrome, December 20, 2026 08:50 UTC cycle.

1. Opened the public [Patient safety indicators — precision catalog](https://jeremyhennessy.github.io/FacilitySignal/product/#hospital-final-catalog?kind=remaining-psi-precision). It showed 52,305 records and page 1 of 2,093.
2. Entered `HOSPITAL`, chose `Facility Name` sort, applied, and clicked Next. The UI showed 31,295 matching rows and page 2 of 1,252. The browser hash remained `#hospital-final-catalog?kind=remaining-psi-precision`.
3. The first visible hospital link for Abraham Lincoln Memorial Hospital (IL:141322, source row 13940) embedded the same bare catalog return in its observed URL. Activated the observed URL directly after the initial browser click did not advance. The expected exact hospital dossier rendered with that hospital as its H1.
4. Clicked its actual **Back to research** link. The live view returned to 52,305 rows, page 1 of 2,093, blank query, and publisher-default `ordinal` sort. No provider, source values, or clinical facts were changed.

The [guarded candidate](final-catalog-navigation-candidate-20261220.md) is still held. On this cycle its exact route and render fragments, sourced from `eeffe3b846d93abdf499d26bb8611025989f4524`, also passed all 25 regression checks under native Node with native URLSearchParams. This supplements the prior JS fixture; it does not pass the changed UI through deployed or mobile browser qualification. Main and the hosted app were not changed. Expected customer-path check after release: Page 2 and all three research controls survive the same round trip for the reported exact record.
