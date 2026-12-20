# Payment search and page restoration: live reproduction and staged correction

2026-12-20 14:20 UTC cycle · exact main `eeffe3b846d93abdf499d26bb8611025989f4524` · candidate based on isolated evidence head `99077fad5ab4381025368a73eac331b03cc6ef83` · not released.

## Verified live defect

In actual Chrome on the [public Illinois MSPB research view](https://jeremyhennessy.github.io/FacilitySignal/product/#hospital-payment?kind=payment-mspb-hospital&state=IL), search **cent**, sort by original **Score**, apply, and go to page 2. Chrome showed **52 matching records of 172, page 2 of 3**. Open [Gateway Regional Medical Center (IL/140125)](https://jeremyhennessy.github.io/FacilitySignal/product/#facility?source=hospital&state=IL&ccn=140125&return=%23hospital-payment%3Fkind%3Dpayment-mspb-hospital%26state%3DIL) from that result, then use browser Back. Actual result: search empty, publisher row order, **172 matching records, page 1 of 7**. No current main manipulation or live app changes were made. This demonstrates the workflow, not an exact SHA attribution to the served app shell.

The first failing layer is list navigation state: the current list changes only its transient controls. Its URL still contains only dataset and state when the dossier link captures its origin.

## Staged correction and native evidence

[Candidate](payment-research-history-candidate-20261220.mjs) remembers the applied search, validated original-field sort, declared association and clamped page in the research hash, replacing only the current list history entry. It restores those values on return and ignores unsubmitted edits when paging. Its filter semantics stay literal and export all matching source rows, not just the visible page. Dossier-local filters do not rewrite the facility URL. Exact record/CSV links remain free of list filters and campaign query parameters. Nonaccepted controls default safely; exact source data and all publisher field/association semantics remain unchanged.

Apply after the [exact-record layer](payment-evidence-exact-link-candidate-20261220.mjs) and the [matched-dossier return layer](payment-dossier-return-candidate-20261220.mjs) on the pinned baseline. [Native Node replay](verify-payment-research-history-20261220.mjs) hash-checks 14 published files and the source JS, and passed 24 assertions of control application, the full 52-row filtered export, exact record detail, page-2 restoration of 25 rows in source-verifiable sort order, unsubmitted edit handling, bad inputs and an unmatched source path. The registry baseline separately reproduced the unchanged hash before the fix. The candidate uses a fixture DOM/history; actual Chrome reproduction above is **the old live app, not the candidate**.

## Release boundary

Main, production, protected workflows and Azure remain unchanged. No source refresh or release was attempted. The existing [#771 one-time read-only restored-runtime gate](https://github.com/JeremyHennessy/FacilitySignal/pull/771#issuecomment-7820175171) remains separate and untouched. Before release, run actual browser Back, Forward and reload on the candidate and check page-2 ordering and exact row returns under seven widths, ordinary and UTM/warm cases, and four legacy widths using the existing guards. Active regulatory PRs are unaffected.
