# Exact national nursing issue aggregates, candidate #765

Checked 2026-12-17T16:23:43.017Z UTC against [candidate #765](https://github.com/JeremyHennessy/FacilitySignal/pull/765) at `773fb91b554354d490c358b97195688e8a31fb66`. This is an independent **data-only** readback; it is not browser acceptance, release authorization, or a second candidate.

- Restored public #761 Pages artifact 17124439227: ZIP SHA-256 `030147e45cca87e29433eb152a00f34afea6032ca6cd989256f8bebc62ed47aa`, unpacked tar SHA-256 `f4c786e9f203256f19a0a5dcc101c869bf75de974b015a46238b1c9ee4e71059`.
- Regulatory manifest `509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948`; directory `36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce` (both SHA-256). All 415 shard files checked by length/hash and exact 14,686 state–CCN provider identities matched one-to-one. The public archive retains 200,387 fire and 418,682 health citation rows; not unique inspections or current problems.
- Recomputed 804 nonempty topic/jurisdiction combinations across 17 exact tag groups, including all zeros represented by omission: row counts, distinct providers, earliest/latest dates, canonical ISO dates and matching fire/health citation families all agreed with the candidate. No tag appears in two candidate topics. Codes are matched literally, not interpreted as active equipment, an unresolved violation, or a purchase requirement.
- California sprinkler cross-check: 2,729 citation rows, 1,096 provider records, May 18, 2018 to September 2, 2026.
- Server-side source reconstruction and client/table/export verification are separate. The previous [NYC source-coverage release](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50096141507) was still in guarded preparation when the data check ran. No change to main, deployment policy, or #765; retain its own exact browser/acceptance gate.

[Reproduce from public Pages tar and exact candidate product.js](verify_national_nursing_issue_candidate_20261217.py).
