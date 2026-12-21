# Filter the combined facility evidence report

2026-12-21 UTC · Isolated product candidate, not deployed or refurbished in the protected runner.

## Reproduction and change

Open a public combined facility evidence report for Florida hospital 101304, home-health 103193 and hospice 101545. On the baseline `d0fa11690f1d6f2f0549a860a4f0c4d58e0338a4`, the page presents 145 entries in three separate provider tables but no way to isolate unresolved evidence. Users reviewing unavailable coverage must manually search each table. The candidate adds a single labelled Evidence to show selector across the existing report, with independent evidence entries under each exact provider. It never sums citations or treats missing evidence as compliance. “No match in retained edition” is separate from “Needs follow-up,” which includes unverified, unavailable, withheld, unresolved and unreported entries. Retained reported zero remains under Retained evidence. Exact unresolved providers remain visible as their own provider status, irrespective of filter. No source data, joins, edition or gates changed. The filter is view-only and resets on reopening the report; the existing full CSV and exact report URLs remain unchanged.

## Verification

Executed actual isolated Chrome with exact Git blob asset pins and production public data. Three public directory SHA-256 checks and exact-key resolutions; all filter states matched the full baseline export’s ordered source-backed metrics and exact links across 360, 390, 768, 1024, 1440, 1920, 2560, 3440 px. The full CSV stayed byte-for-byte identical when downloaded from the follow-up view at 390 and 1440 px. All 145 rows remained available: 127 retained, 8 no match, 10 follow-up. These are report entries, not inspection counts. An injected home-health source HTTP 503 stayed in follow-up; rows for the other providers did not change. Corrected candidate preserved table-local scrolling with no new page overflow or browser exceptions. Checks cover the public combined route; restored-runner, complete legacy acceptance and production are not claimed. Candidate JS blob `f607ca4be771cc27dc23c9a5877af1989c3a9649`; index blob `959a666ea3602d9760642444231ce2f5f47c790a`.

[Browser replay](../scripts/check_combined_facility_evidence_follow_up_20261221.cjs). Protected main `eeffe3b846d93abdf499d26bb8611025989f4524` unchanged; the existing restored qualification gate remains in force.
