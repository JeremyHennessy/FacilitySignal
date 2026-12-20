# FEMA county evidence: exact edition links and consistent jurisdiction

## Confirmed at the main renderer

With `#counties?state=CA&fips=36061`, the original county renderer opens **New York County, NY** from the actual FEMA file despite the route's explicit California context. It then offers a Back link to California. The source itself and the five-digit FIPS lookup are correct; the first failing layer is detail-route validation. The county CSV currently has publisher rating and edition, but no precise way to reopen that edition from the downloaded row.

## Isolated candidate

The [small patch](county-risk-exact-link-candidate-20261220.mjs) checks any explicit state against the exact FIPS match. Consistent older links without a pin still work. A supplied edition hash requires a five-digit FIPS and must be the pinned publication hash; stale/malformed inputs fail rather than opening a different record. Both current CSVs keep all existing columns and add a clean same-app URL with the actual jurisdiction, zero-preserved FIPS and edition hash; no outer query context is copied. The detail also exposes a clean internal link. A valid list-origin Back link retains its filters separately. Directory handoff stays jurisdiction-only; it does not give a facility or property a county risk rating, insurance conclusion, or asset attribution.

## Verification and release state

Exact main `eeffe3b846d93abdf499d26bb8611025989f4524`, [FEMA county projection](https://github.com/JeremyHennessy/FacilitySignal/blob/eeffe3b846d93abdf499d26bb8611025989f4524/web/fema-county-reference.json), December 2025 v1.20. The [replay](verify-county-risk-exact-link-20261220.mjs) ran 6,478 assertions in the hosted JS harness. All 3,232 county or county-equivalent links round-tripped to their exact source. Autauga, AL preserved `01001` and all 19 hazard literals, and the California coastal-flooding CSV retained all 58 ordered source rows. The conflicting, malformed, stale and pin-without-record cases refused. The replay tested the actual renderer with a minimal simulated DOM; it did not verify Chrome/mobile or a hosted release.

Review-only evidence branch. Existing [#771 qualification](https://github.com/JeremyHennessy/FacilitySignal/pull/771#issuecomment-7820175171) remains separate, with no matching authorization visible. No production, private data, scheduler or source-admission changes.
