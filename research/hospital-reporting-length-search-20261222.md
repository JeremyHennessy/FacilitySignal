# Filter hospital cost reports by actual reporting length (review candidate)

Base `db2c726d6b5446211a9f7e74fe4f0b6d04527e75`. Adds **Reporting length** to the hospital accounting search, with inclusive calendar-day counts directly beside each filing period. Under 365, 365–366, and over 366 days distinguish the length of real historical reports before a customer sorts by dollars. The derived length is not a CMS designation, an annualization, or evidence of a complete fiscal year. Existing comparison still requires identical begin/end dates, not merely matching day counts. Existing CSV columns and original source amounts are preserved; exports follow the exact filtered rows. Duplicate or invalid duration filters reject rather than fall back to a wider search.

## Source reconciliation

Independently rehashed the public FY2024 HCRIS-capacity projection `48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5`: 3,561 eligible retained report identities. National length buckets were 140 under 365 days, 3,403 at 365–366 days, and 18 over 366 days. MA had 6, 46 and 0, respectively. MA hospital CCN 224047 / report 782555 spans November 22 through December 31, 2023, 40 inclusive days. This is the admitted historical cohort only, not all current hospital filings.

## Verification

Chrome rendered the candidate at eight widths, 360 to 3440 px. At 390 and 1440, national and MA bucket counts matched independent UTC arithmetic; the MA short-period CSV exactly matched the six source report keys. Form selection, exact report open, Back/Forward, return action and reload preserved the duration filter. Duplicate duration and corrupted capacity bytes did not substitute results. The previous browser candidate had no filter. Candidate JS `03846740c77b214d114058ae9f1b5f0be56402a0`; HTML `12e9352be950cccf6b6e8e3d76ed4ce4a0363248`; asset stamp `c1694bcbd4c0184b`. Published assets were separately rehashed unchanged.

Replay with `BROWSER_EXECUTABLE` and `PLAYWRIGHT_MODULE` set: `node scripts/check_hospital_reporting_length_search_20261222.cjs`. This is verified on the isolated branch only; the existing exact-main guard still blocks production. No release, private data exposure, workflow dispatch, Azure write, or source admission.
