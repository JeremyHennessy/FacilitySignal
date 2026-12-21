# Browse every exact retained survey group in a saved date comparison

**Status:** Isolated candidate only. Runtime [5aac4470fc87](https://github.com/JeremyHennessy/FacilitySignal/commit/5aac4470fc87884f8d228eabf97e70d46f72637b) from f618e269187e4ceeb6a166d4b0a9404bdfd8589a, main eeffe3b846d93abdf499d26bb8611025989f4524. No deployment or data admission.

## Reproduced defect

The date-range view showed only the newest 12 qualified groups per provider. Older groups were already exported but could not be opened from this view. In exact prior Chrome using published pin-verified Florida data and the interval 2010-01-01 through 2026-12-31, CCN 101304 had 19 groups, 103193 had 19, and hospice 101545 had 67; only 12 displayed in each. The CSV already matched all 105 source groups plus one unsupported nursing record. This was a product-access limit, not missing source data.

## Implemented behavior

Added Newer/Older controls only when the verified date result exceeds 12 groups, with each provider independently paged, a live range announcement, bounded rendering, valid disabled states, and local history-entry restoration on Back or reload. The selected route and date key are unchanged; another date range does not inherit a page. Following any link uses the existing exact route, edition, date, event and reporting authority. No change to source data, selectors, CSV ordering/fields, unavailable or unsupported states, directory admission, styling, or scope. HTML only refreshes the changed JS cache stamp.

## Exact testing

In rendered Chrome at 360, 390, 768, 1024, 1440, 1920, 2560, 3440 px, followed the full sequence of all 105 verified group links in order without repeats, checked boundaries and keyboard behavior, and parsed the unchanged 106-row CSV against independently rebuilt Florida source groups. At 390 and 1440 px, opened the sixth hospice page event I8FY12 dated 2022-02-16, confirmed the exact observation route, and verified Back and reload recover that page and a separate previously paged provider. Newer navigation and a different single-date range behaved as expected. The source 503 remained unavailable without pager or invented evidence; the other providers retained their exact evidence. Viewed a 390 px screenshot showing the final seven hospice rows and focus on the group range; no document overflow or browser errors.

The browser used exact Git-pinned runtime bytes with public CMS manifest and shard SHA-256 validation, and verified the still-hosted HTML, JS and CSS separately. The production assets are not the candidate. [Restored qualification 50148797391](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50148797391) still skipped its qualification job. Preserve the #771 recovery path and #783 ownership; do not infer deployability from this isolated run.

[Reproduction](../scripts/reproduce_saved_survey_date_range_twelve_group_limit_20261221.cjs) · [Candidate acceptance fixture](../scripts/check_saved_survey_date_range_older_groups_20261221.cjs).
