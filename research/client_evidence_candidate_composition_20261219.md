# Offline composition of six pinned FacilitySignal candidates

December 19, 2026. This is compatibility evidence, **not a merged branch**, a release order override, or a substitute for the reserved test. Production still serves the last accepted release and main remained `eeffe3b846d93abdf499d26bb8611025989f4524` during the check. No Actions dispatch, source admission, Azure access change or private input was involved.

## Exact reviewed patch inputs

- #771: `2cc9c9002f5f09d7ad3e4e1e8e9b836074a6e60e`
- #789: `5a7fc12fd3d5b743d4329a5ef8b87e442f6123cf`
- #790: `bb99e3137cc9018e531449507a812812e4d9e8a3`
- #791: `3e1188a294a5afb14e8d38402bf7993586d9ae38`
- #792: `b477c440b5576bf69182f79ee69079e8197a40e8`
- #793: `430ab4acf235a0aa81be50ef648482eea5a6d872`

#792 is a child of #791; do not replay its parent delta twice. The shared-address stack, including differently based #788, remains separate and was not mixed into this run. For #771 the tested bytes are the reserved revision, not an alternative or approval.

All 29 changed-file outputs independently matched the exact candidate blobs when replayed against each listed base (#792 against #791). Then apply the same non-HTML hunks in the listed order on an isolated reconstruction of main: apply an exact original-context match at the expected offset, otherwise require exactly one matching context. Each hunk matched without dropping context or choosing between competing replacements. The HTML changes all touch cache stamps. Do not stack those six individual stamps: regenerate only the combined product JS and client CSS tokens from their exact combined bytes, preserving all other tags including the base CSS pin.

Resulting SHA-256 values:

- `product/index.html`: `e2c99214dc91b6761096d1e2adeec7a159fefc0fa280472719b722b1a64c0997`
- `product/product.js`: `9a73bb21386c9202b8a5d82aa35fa3d1826e06754e8be170a5019227b1881071`
- `product/client.css`: `5fa84ff107c67723dc63a7b14e8e89ad0ffd70271914a562ebe7f69bb8222003`
- `scripts/test_greenfield_product.py`: `e04aba902d27a1c9ddb8f62e86d3488320148e2353ff52aadcb86ae5394c919a`

## Replays against accepted public bytes

Rehashed the accepted [Pages payload artifact](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50064772447/artifacts/17124439227): outer SHA-256 `030147e45cca87e29433eb152a00f34afea6032ca6cd989256f8bebc62ed47aa`, inner tar SHA-256 `f4c786e9f203256f19a0a5dcc101c869bf75de974b015a46238b1c9ee4e71059`. Extracted only previously accepted public namespaces needed for the existing fixtures. An initial glob used the wrong EMTALA directory alias; listing the tar gave the exact `web/cms-qcor-emtala` path, whose manifest SHA-256 was verified as `3f031da1b74a89b68b8c234f8833fe80f9010e4ed21cc60d96f2288778757713`.

- Combined Node syntax check and Python compile passed.
- Dialysis: 2,194 registry/service pairs, 37,298 field comparisons, 11 negative paths across 52 jurisdictions.
- Hospital fiscal: 8 Arizona public shards, 34 matched reports and 268 exact CSV rows; same in-app links, stable plain/tagged routes, no original source cell changed.
- Exact CMS registry: 62 URL, pin, namespace and negative assertions.
- EMTALA: 390 public shards, 11,772 complete source rows, 2,665 provider/state keys and 4,822 exact groups. Twelve renderer samples, 48 denial cases and seven reused bare event IDs were checked by the candidate fixture.

These checks show that the available features can be reconciled without product-source conflicts or changed retained fields. They do not prove formal release compatibility, comprehensive browser behavior, or exact restored-runtime acceptance. The guarded #771 check stays first and unchanged. Candidate #792's own mobile Chromium pass is recorded separately; #793 standard verification passed for its test-only child, whose [browser candidate](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50529074332) was still running when checked. Recheck exact revisions and do fresh protected/browser verification at the point any integration is allowed.
