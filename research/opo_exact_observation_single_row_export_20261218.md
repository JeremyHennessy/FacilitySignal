# Download the exact CMS organ procurement observation without widening its scope

The previous [qualified candidate](https://github.com/JeremyHennessy/FacilitySignal/commit/0f00db30093d23984282a03f4f5954a32ffd6a3f) opens the correct original CMS source row. It only exported the complete survey group, so a dossier reviewer following one observation still had to manually separate it from neighbouring rows. The new [draft head](https://github.com/JeremyHennessy/FacilitySignal/commit/58c1fe1837b9c63157b71de65462b76d57424950) adds a distinct single-row download only to the verified source-observation card. The export uses the same source record fields and edition/capture provenance (FS-021) as the complete-group export, which remains unchanged. Memos are still labeled separately from deficiency tags. No property identity, compliance status, private data or new source is inferred.

Offline evidence: 917 exact source-row routes, 917 row-scoped registry return routes, all 917 one-row export comparisons, all 917 unchanged group export comparisons, and 1,842 bad-route checks matched the sealed 917-row payload. Verified manifest SHA-256 `b72d9c8849219baeda87b2afeabc70f1ec2102e87d04e5398c75300844b6ec7a` and data SHA-256 `b7213eccf433f5b797aa43ec6d8fbde4625010e951a05b7302dfa3c77f46fc31`. JS syntax, Python test compilation and asset-stamp parity passed. The candidate was read back byte for byte before the nonforced draft update.

Candidate SHA-256:

```
e733f08752f19b59cae000ba7a4c034b14f749a8f9737f5914e28507dfddd36d  product/product.js
e139dca12c393d448a6d2721eea488da9dcfb76077c96d22a92130265cf4194b  product/index.html
3425509182a9cc26d4141613eb217ca32ed6350d214d0ad9efd475203aaf23aa  scripts/test_greenfield_product.py
```

The seven-width suite now explicitly requires the single-row file/header/source parity, the unmodified complete group CSV, the observation heading in view, exact-row screenshot, original iQIES registry return to the pinned row, and safe refusal. These are assertions added to the successor, not a claim of browser success yet. Preserve the earlier seven-width qualified SHA and its report; the four-PR composition rehearsal covered that earlier head only.

Main remains `eeffe3b846d93abdf499d26bb8611025989f4524`, with previous guarded preparation failure and lead-owned #771 untouched. The release and source-use boundaries, existing public routes and hourly custodian are unchanged. Next: qualify Chromium and inspect the actual direct-row renders for the successor; only then consider the next allowed guarded integration.
