# Find exact historical CMS cost reports from saved providers

Isolated runtime: `4ae4ce7908ae7867e21312ee2a9386ea181f0139` (retained on the existing candidate lane); checked 2026-12-21T09:51:49.651Z. Production was read and rehashed, not updated.

The **Portfolio evidence report** can now find existing public FY2024 reports for saved hospitals and nursing providers. No report cohort is requested until selected. Exact provider state and CCN, report key, fiscal dates and publisher edition stay attached. Report outages, unmatched providers, no match within this selected cohort and ambiguous overlapping periods do not become zero counts or alternative report links. Nonapplicable categories are not included. The scoped back link returns to the same saved report list. The report CSV includes only verified report keys and clean links that reopen without a saved portfolio.

No new source or private material was served. No Azure writes, license or cost changes. Historical cohort coverage does not establish complete filings, current occupancy or property ownership.

## Reproduction and acceptance limits

[Scoped Playwright replay](verify-portfolio-historical-report-discovery-20261221.cjs) pins all four exact runtime assets, verifies the published source pack and directory digests, and checks the same customer journey at 390, 768, 1024, 1440, 1920, 2560, 3440 viewport widths. It verified report 798909 for hospital AZ 031309 (October 2023 through September 2024) and report 1421179 for nursing provider AZ 035070 (calendar 2024) against the exact public manifests. A real unmatched directory provider remains unlinked, nonapplicable dialysis is excluded, fresh-browser CSV links reopen the exact report, the return link restores the filtered list, and an injected hospital report outage retains nursing evidence. Whole-document width and page errors checked.

This was a rendered isolated checkout against pinned published files, not the full restored/greenfield/guarded acceptance suite or a deployment. Main, the combined reserved candidate and the #771 authorization gate were not changed. Do not count this slice as live until actual guarded acceptance.
