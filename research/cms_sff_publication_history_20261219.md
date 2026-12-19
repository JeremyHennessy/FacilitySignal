# CMS Special Focus chronology: the October direct link is now a December alias

December 19, 2026 UTC · aggregate, offline qualification; no new product admission.

The official direct October PDF request returned a **301 to the November-named PDF**, and its delivered bytes match the posting updated December 2. The requested filename and older indexed search preview are not reliable edition identifiers. The published CMS archive independently supplied the genuine October posting (printed update October 28). A two-date dossier comparison is now reproducible without treating the same file as two months or downloading the entire archive.

## Conclusive transport and edition evidence

- [CMS program page](https://www.cms.gov/medicare/health-safety-standards/certification-compliance/nursing-homes) identifies the [December 2 posting](https://www.cms.gov/files/document/sff-posting-candidate-list-november-2026.pdf) and links the [historical archive](https://www.cms.gov/files/zip/sff-list-archive-november-2026.zip).
- The [old October URL](https://www.cms.gov/files/document/sff-posting-candidate-list-october-2026.pdf) responded HTTP 301 to the November-named URL, effective HTTP 200. Its SHA-256 `581c28e550f7c8114341a634514b95b25cd6099bf9c272adecdfe30e332a2d75` and December update footer match the current PDF. The historical parser rejects that response in the October position with no output.
- The official ZIP reports 109,324,437 bytes and honored two HTTP 206 ranges: `109193365–109324436` (central directory) and `20369729–22141228` (one member), totalling 1,902,572 transferred bytes. The central directory contains 214 members. Exact member name: `SFF Posting with Candidate List -  October 2026.pdf` (two spaces). Local and central headers agreed; member CRC32 `65d66ff1`, PDF length 1,851,494, PDF SHA-256 `b2857bf3cda8ac86da7e97f3fd9b2f3c5bad8fcadb229f6dc8cbf923c0059370`. The two saved ranges and the recreated member were hashed, not the whole ZIP.

## Two-edition comparison

| Measure | Count |
|---|---:|
| October rows / distinct state + provider keys | 660 / 643 |
| December rows / distinct state + provider keys | 661 / 645 |
| In both editions | 587 |
| Same set of table memberships among the 587 | 569 |
| Different table-membership set among the 587 | 18 |
| Listed only in October / only in December | 56 / 58 |

All 1,321 reported row occurrences in the two files match one exact provider in the [already published nursing directory](https://github.com/JeremyHennessy/FacilitySignal/blob/eeffe3b846d93abdf499d26bb8611025989f4524/web/public-directory/nursing.json), pinned release October 28. Of the 56 October-only exact keys, 54 were candidate-only, one was on the graduate list, and one was on both the graduate and candidate lists. All 58 December-only keys occur in the candidate table only. Two keys moved from participant-only to graduate-only **in the published tables**; two moved from candidate-only to being listed in both participant and candidate tables. Other overlaps also survive. Names are not compared, and non-observation does not establish present status, graduation, closure, removal from the underlying program or absence of a finding. A change between snapshots is not the event date. Keep all table memberships and their evidence locators.

The [range reconstruction tool](extract_sff_october_range_20261219.py) is offline, verifies both pinned windows, member compression/CRC/length and PDF digest, and refuses an unexpected window. The [comparison](compare_sff_publisher_history_20261219.py) verifies both editions before parsing, checks every provider number independently against PDF first-column word boxes, preserves state and literal provider IDs, and tests same-state and wrong-state/overlap cases. Re-running the original December-only audit with the generalized parser produced byte-identical JSON. The scripts emit only aggregates. To reproduce the fetch, request the two exact ranges above from the linked CMS ZIP and verify the full `Content-Range` header before using the saved bytes. Do not store row extracts, PDF payloads or raw held flags in an application pack.

No Care Compare local-only field was accessed or admitted. No public status badge, data payload, Azure object, production file or release gate changed. The result qualifies the chronology logic for separate source-admission review only. Any future dossier view must show **publisher-reported listing by edition**, separate from current certification, enforcement, facility operation or risk scoring.

## Exact provider dossier lookup (offline qualification)

[Research-only resolver](resolve_sff_dossier_history_20261219.py) now returns the two dated observations for one literal nursing-directory state/provider key. It retains all table memberships and occurrence locators, links directly to the December PDF page, and gives the authoritative ZIP, exact member, digest and PDF locator for October. The retired October URL is never constructed. If one edition is unavailable, no comparison is rendered; a source not loaded is not a verified “not listed.” Unknown, wrong-state, invalid and ambiguous directory keys never fall through to another provider. No current certification, program, risk or enforcement state is inferred.

Local replay used the pinned public PDFs and published directory. It matched all 1,321 source occurrences across 14,686 exact provider lookup paths and repeated every lookup with one edition missing. Eighteen synthetic checks covered identity, duplicate locators, wrong-state/leading-zero keys, two reported memberships, page links and archive identity; the aliased December bytes were refused in the October slot before output. The CLI prints aggregates only. This is the history contract for a future dossier: the module is not loaded by `/product/`, and no provider rows, held fields or source bytes were committed. Public source admission and the separate protected release queue remain unchanged.
