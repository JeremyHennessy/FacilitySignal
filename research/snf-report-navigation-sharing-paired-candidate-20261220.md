# One reviewable nursing statement navigation and sharing candidate

Built against exact main `eeffe3b846d93abdf499d26bb8611025989f4524`. This is a single candidate artifact, not an admitted change. It combines [the exact-report Back fix](snf-exact-report-return-20261220.md) and [the portable nursing CSV fix](snf-statement-portable-exports-20261220.md) without taking over #771, #790, #788 or any broader project lane.

Apply [this exact two-file patch](snf-report-navigation-sharing-paired-candidate-20261220.patch) once to the pinned baseline; it already carries the correct HTML cache stamp. Do not apply the individual predecessor patches in addition. Only `product/product.js` and `product/index.html` change in the candidate. No dataset, style, admitted field, report identity or source condition changes. Current report becomes text only on its own contract-personnel panel; report links elsewhere retain their behavior. Shared nursing cost CSV report links remove only the incoming page query, retaining the exact report identity and each evidence cell.

| Asset | Main Git blob | Local candidate Git blob | Local candidate SHA-256 |
| --- | --- | --- | --- |
| product.js | e1cff852978214ac513754ac836ff49e6aa66492 | 6bd9978975d0a2b7cbb6d86e90b75d55bb0ced74 | c21efcf8f3becce41c5909d41f97ddbe3f87e1f5cd1b3d95e006a489f7d47245 |
| index.html | 971fee4f0977b29aca93a9dac5c4cef5ae659e27 | d276b385c150e0f7e65a5852ba76998fe43859f5 | e2ab24f70739ab064cd7a5fb713a661a557f64e740ff823517dfc8d91f623015 |

Independently checked main full-file hashes, applied the two original diffs in both orders with identical candidate bytes, regenerated the cache stamp with the unmodified repository script, ran Node syntax on the exact full candidate, and applied the combined diff to clean main bytes to reproduce the same result. Replayed the checked-in 27 modeled-route and 80 emitter assertions separately. These test inputs contain synthetic values, not private finance. Treat 107 as scoped regression assertions; there is no restored-runtime, ordinary/UTM/warm Chrome, full suite, or live candidate acceptance in this receipt. No production mutation, protected workflow trigger, Azure read or approval reuse. Next integrate only after the exact recovery is independently accepted and the queue owner has reconciled the candidate.
