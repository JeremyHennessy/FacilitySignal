# Public nursing evidence: downloadable, checked reading list

Exact browser-tested runtime `1b1191973fa1787a659a1f6a326371a277255144`. Candidate scope only, not deployed.

Customer workflow: save a nursing health/fire finding or same-tag comparison, open **Portfolio → Nursing evidence bookmarks**, then choose **Download checked evidence list CSV**. The exported report can be passed to a colleague, but saves no account or notes and never contacts a recipient.

The existing browser-local list supplies pointers, not source truth. Export checks the retained public date/hash, exact state and CCN, family, source position, saved tag and same-tag comparison before attaching dates, historical scope/severity codes and standalone evidence URLs. Visit parameters are stripped. An unavailable edition, failed source, or inconsistent identity remains on its own row with the explicit status and no evidence dates or hyperlinks. A malformed saved list is neither exported nor mutated. The bound of 60 existing entries is unchanged; at most three source verifications are active per download, reusing the exact loader and deduplicating per provider. Navigation away or replacing the panel stops any stale download. Nothing reads protected sources or publishes browser state.

Browser replay: 7 widths (390 through 3440 px), two mobile/desktop UI save → export → exact comparison → Back journeys, 8 negative outcomes over invalid position, stale edition, cold source 503, and malformed local storage. Exact source record 035070 AZ; health F0600 row 3 and fire K0363 rows 2/4. Files and source pins are in [the exact receipt](public-nursing-checked-evidence-list-20261221.json). Initial test provisioning on wider widths wrote synthetic storage but stayed on the same hash; it needed a real reload for the UI to read the new test fixtures. No candidate change was needed for that fixture problem.

No changed public data, workflow conditions, release gates or deployments. The rendered acceptance here is isolated and does not substitute for the restored/production suite.
