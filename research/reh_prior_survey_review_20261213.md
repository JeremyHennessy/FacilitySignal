# Rural Emergency Hospital predecessor-survey card: isolated product review

**Status:** IMPLEMENTED AND LOCALLY CHECKED, NOT ADMITTED OR DEPLOYED.  
**Pinned application:** `b03ec1736483eaea2c461ffabc594d0fa2b35d0b`; exact `product/product.js` SHA-256 `4cc5719816d3b8eecaa5c1130d698eed991a5f39295669c617d0e13dda057999`.  
**Source evidence:** [November Hospital Enrollments and exact QCOR pack qualification](cms_reh_lineage_qualification_20261213.json), checkpoint `8afe55a4e3117b9820ec25f5b014c10a2c860e72`.

## What this enables

A current Rural Emergency Hospital dossier could show CMS-reported previous provider numbers and open the latest retained, strictly earlier Critical Access Hospital survey event for each number. This is especially useful when a former number is absent from the current directory. The enrollment date, old survey date, exact old state/CCN and edition stay separate. The section is not a combined compliance timeline; it does not relabel old observations as current findings, property identity, correction, ownership, certification or no inspection.

The [CMS July 2026 Hospital Data Guidance, §3.8](https://data.cms.gov/sites/default/files/2026-07/Hospital_Data_Guidance.pdf#page=10) defines the field as earliest approved REH enrollment and the pipe-delimited old identifiers as the latest end-dated CCN for each linked enrollment. Its §5.2 says these files contain current approved enrollment records, not a complete historical enrollment record. [CMS’s data dictionary](https://data.cms.gov/sites/default/files/2026-07/Hospital_Enrollments_Data_Dictionary.pdf#page=2) independently defines the former hospital or CAH fields. [CMS certification guidance](https://www.cms.gov/files/document/qso-24-20-reh-revised-2024-09-06.pdf) is separate. The recorded CMS catalog publisher license supports a prospective review of these specific public fields, not application admission or a blanket license for private evidence or related files.

## Exact national intersection

Reconciled the 78 dated publisher predecessor edges against the 22 previously qualified CAH state shards on exact pinned main using the source manifest, state, original postal qualifier and previous identifier. Confirmed the 27 unique successors with earlier evidence, then intersected with the exact current hospital-directory state/CCN keys. All numbers in this table come from the retained bounded editions.

| Cohort | Successors | Older ID associations | Earlier observations | Reported survey groups | Memo observations | Same-day/later excluded |
|---|---:|---:|---:|---:|---:|---:|
| Exact current hospital dossier | 23 | 24 | 1070 | 174 | 172 | 5 |
| No exact current hospital dossier | 4 | 4 | 184 | 33 | 37 | 0 |
| Total with earlier CAH evidence | 27 | 28 | 1254 | 207 | 209 | 5 |

There are 44 exact current dossiers in the dated publisher cohort, including 21 with no earlier match in this **CAH** edition. Do not infer no general-hospital inspections. Four exact active predecessor associations tie on the latest date; each distinct event remains an independent link, ordered by its original event token. The current Washington example, old `501311`, has 122 earlier observations and 15 groups. Its latest `4WC911` is memo-only. The actual existing [Nebraska detail](https://jeremyhennessy.github.io/FacilitySignal/product/#cah-regulatory?state=NE&ccn=281330&event=WG8D11&date=2022-09-26&edition=3155a2152874f5b89767de4834b6e500dcaeed78020a6350b6078c824089c386) opened in Chrome and showed event `WG8D11` on 2022-09-26, 10 matching observations and the native export control; the export itself was not downloaded in this review.

## Candidate and checks

- [Model and accessible native DOM panel](reh_prior_survey_review.mjs) is isolated under research and is not imported by `product/`. It accepts only an exact matching hospital dossier and a separately admitted/pinned enrollment row supplied by the caller. It has no collector, remote calls, production writes, tenant handling or URL admission flag. Caller must use existing verified CAH manifest and shard loading; the new code does not vouch for unverified input merely declaring the correct hash.
- [Reproducible local fixture](verify_reh_prior_survey_review.mjs) checks the baseline JS SHA and extracts the **actual** canonical CAH parser. Tests cover typed identity, leading zero/alphanumeric preservation, predecessor plurality and same-day ties, unsupported edition/date/route refusal, wrong state, same-day/later exclusion, duplicate retained ordinals, memo-only wording, publisher blanks and unavailable sources. It verifies exact hash destinations, DOM labels and text, and checks the Washington case against actual already-served CAH rows. Run from this review branch: `node research/verify_reh_prior_survey_review.mjs`.
- The isolated candidate passed Node syntax and the focused fixtures. The cloud browser could not connect to the local fixture (connection refused), so the candidate has **not** passed live desktop/mobile or visual verification. The separate successful Nebraska Chrome check concerns the **unchanged** production destination only.

## Release gate and next step

In Chrome the owner-only private financial workflow had zero dispatches; existing guarded main remains unchanged. No public pack, enrollment rows, Azure state, main, open PRs or actions were changed by this review. Only this isolated card and aggregate findings are recorded. After the reserved financial work and explicit source/field delivery admission, reuse the established Azure-derived process rather than introduce a source pipeline: admit the defined lineage fields, use exact current dossier identity and one existing state shard, and qualify WA memo-only, NE mixed, one four-case date tie, one former ID missing from the current directory and a null/absent case. Validate on the established seven widths and restored delivery. In parallel, test the 21 unmatched dossiers against any already-admitted general-hospital QCOR evidence by exact predecessor state/CCN and strict date; keep source grains separate.
