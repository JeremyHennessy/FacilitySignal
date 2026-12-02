# CMS hospital completeness — first execution slice, 2026-12-02

The current CMS Hospitals topic displays 77 datasets; reconcile current exact metadata rather than hard-code a permanently fixed count. The new register enumerates all Hospitals-theme entries and separates unverified downstream stages.

## General Information (xubh-q36u)
Pinned November 12, 2026 source: 5,435 rows, 38 original fields, SHA-256 ff2a82a7149975fb86348e7f901aa3bcd9f3701e8b0ecd0ab34702df193ff559. Existing national archive contains reduced provider data; prior institutional projection includes emergency service status only. Prior field crosswalk research/hospital_column_semantics_20261126.json covers 38 fields but did not approve public row-level clinical publication. This candidate recovers exact omitted field literals, full source/directory parity and source-native missing values using the existing source archive. Telephone presence-only hold preserved; unqualified free-text footnotes rejected. Independent fresh-runner readback required. No new storage architecture.

**Status: implementation candidate, not acquired/archived/production accepted at time of commit.** After exact candidate tests, run trusted main archive/readback, independently reconcile receipts and update existing archive inventory. Then build a qualified app delivery pack from the restored source; extend native hospital dossiers and exports under existing Pages pipeline. No public promotion before field qualification, Blob delivery and actual seven-width live acceptance. Continue HCAHPS hospital/state/national and remaining catalog.

## Priority 0 checkpoint
Timeline PR #425 merged at 9a0eb7012a5778d15d69e2f1b1b249b1fc3d3dd7; ordinary live run 46896079843 success, live artifact 15615675053 digest sha256:5f8979b54df2c70ee06cfd64b366fb9621f90e7af47c614aa24bdd02407a14c3. Actual live screenshot inspection remains required. Restored Pages preparation 46896079762 success, deploy and live jobs skipped. Pages mode remains owner-gated; preserve branch-based last-known-good delivery, no mirror removal.

LEIE archive/readback 46896930791 both report success; independent receipt inspection and inventory reconciliation remain. New CMS priority supersedes continued peripheral probes.
