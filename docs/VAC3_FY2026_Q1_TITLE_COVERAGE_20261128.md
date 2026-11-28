# FY2026 Q1 VAC3 coverage review

The public [VA VAC3 catalog](https://catalog.data.gov/dataset/va-community-care-comparison-vac3-fy2026-all-facilities) lists the department's quarterly VA/community benchmark materials and a public-domain designation. The exact vendor ZIP obtained via the catalog was 3,791,089 bytes, SHA-256 `5652b770c67e66bae74975b77a3fb4657b667a0b4dff33cefd1cf36a1e9f29c5`. Its ZIP integrity check passed. It contains 132 hospital-system workbooks, a measure-date PDF, the VA readme and two directory entries.

## What was established

- All 132 workbook titles are distinct, show up in the facility-value column header, and exactly equal the 132 literal names in the type-corroborated VA subset of the pinned November 12 CMS hospital projection. A fresh, bounded two-field [CMS query](https://data.cms.gov/provider-data/api/1/datastore/query/xubh-q36u/0) reverified exact membership of the full 164-record federal cohort and 132 VA / 32 DoD split. No normalization was needed for the title comparison.
- The audit did not find explicit CCN/provider-number, station-ID/number, or street-address/postal labels among the cells, using the replay's limited label patterns. This supports title coverage, **not** authority to connect workbook measures by exact native ID, campus, or property. No row-level joins or metrics were released.
- The FY2026 Q1 workbook label describes the edition, not an across-the-board observation period. The supplied VA measure-date PDF uses, for example, April 2024 through March 2025 for OP-18B, January through December 2024 for OP-22, and July 2021 through June 2024 for several mortality measures. Some underlying VA values come from CMS; the datasets are not independent performance corroboration. Preserve the measure ID, time window, provenance, unit and precise missing-value status before any metric integration.
- No title or workbook path had Big Spring, West Texas, or O'Brien cues in this archive. [VA's own station 519 page](https://www.accesstocare.va.gov/FacilityPerformanceData/FacilityDataResults?f=519) nevertheless names the Big Spring facility and address. This is a reason to keep native VA station identity and source-specific coverage, not to infer no facility or no data.

## Offline replay

The command uses separately obtained bytes for the source archive, the pinned public directory and the literal CMS two-field projection. It makes no network calls. It uses OpenPyXL read-only mode without external links or macros. The exact ZIP and CMS response checksums are in the aggregate receipt. If any input drifts, review it separately rather than loosening the pin.

```sh
python scripts/audit_vac3_title_coverage.py VAC3_FY26_Q1.zip web/public-directory/hospital.json cms_types.json
```

This is a national source admission checkpoint, not a collector, refresh schedule, metric publication, Azure move, federal crosswalk, or property verification.
