# Exact historical survey identifier lookup — isolated candidate

When working from a report or export, clients can choose **Exact reported identifier** in the existing survey browser. It requires the complete identifier from the selected CMS source family, preserves date and record-kind filters, and carries the selection back from the evidence group. It does not match substrings or switch to another provider. Existing searches and saved links still use the complete-family path by default.

The exact path verifies the pinned manifest and only the selected identifier's shard, rather than every populated shard needed to certify a broad search. It uses the existing exact survey row validation and no new input data. Narrow results are explicitly source-native, never a directory/property match or a statement of compliance. A failed required shard blocks the result and export; an unrelated shard is not requested. The broad search still refuses incomplete families.

## Verification

- Exact candidate runtime `b1b9925cc31d074cae754a8cc880b1366c99355a`; all four product assets preserved/rehashed where applicable, with the updated front-end script referenced by its content digest.
- Actual isolated Chrome at 390, 768, 1024, 1440, 1920, 2560 and 3440 pixels. Seven scoped searches and six distinct retained source families. Every search fetched just the manifest and its selected shard; checked group-vs-search CSV equality, source family/identifier/date/event/ordinals, unchanged source-state blanks, canonical deep links and return state. Mobile and desktop also used the form and browser Back.
- Invalid partial and duplicate identifiers and a mismatched group context were refused without a source lookup. A valid date exclusion showed no result or export. Simulated selected-shard outage showed no substitute or export. Under the same unavailable-unrelated-shard condition the broad family correctly refused partial results; with all assets available its known FS-027 query requested 33 source paths and resolved normally.
- The [browser fixture](../scripts/verify_exact_retained_survey_identifier_20261221.cjs) and [receipt](exact-retained-survey-identifier-browser-receipt-20261221.json) record exact inputs and browser scope. These are candidate checks, not restored-runtime, complete legacy or live release acceptance.

No Azure writes, new source admission, reserved candidate changes, or deployment. The live asset comparison remained the previously served `316ab1db12b862553b6cd546ab78215c145f8eff`. The known guarded failure is still unclassified; this optional exact path was not substituted for the existing broad acceptance fixture or gate.
