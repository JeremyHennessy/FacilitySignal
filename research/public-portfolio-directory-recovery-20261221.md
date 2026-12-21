# Saved-portfolio dossier links honor exact directory evidence

December 21 UTC. **Verified isolated candidate only; not approved release or live acceptance.**

## Defect and reproduction

At `08ae6f8fd9d7813a2960d4d563916d668d814f0b`, the portfolio evidence table unconditionally used the saved identity to create an apparent exact dossier link. Browser reproduction found it for a deliberately unmatched AK nursing identifier, and for verified AK nursing provider 025039 while its current directory request was deliberately returned 503. The live product JS blob `f23dd54feebc92bf97a5baa043658ab0dfea8c3f` contains the same unconditional line; the controlled outage was simulated only on the isolated browser fixture. The app did not confirm the unmatched provider was real. The defect was a misleading link, not a false provider association.

## Exact scoped fix

At runtime `d3efe7c260c827817805a750853258ac8dddff32`, matched records retain their original dossier link. A genuine no-match against a verified directory gets a scoped public identifier search, not an exact dossier link or an alternate identity. An unavailable directory gets no exact link and offers a manual retry on the same filtered report. The retry neither modifies saved records nor adds a browser-history entry. Keyboard focus returns to the updated status. Separate citation and fire-summary uncertainty remain intact; no persistence, admission, source, enforcement filter, or workflow changed.

## Verification

- [Original behavior replay](../scripts/reproduce_portfolio_unverified_dossier_links_20261221.cjs) against exact parent runtime.
- [Candidate replay](../scripts/check_portfolio_directory_recovery_20261221.cjs) in actual isolated Chromium: 360, 390, 768, 1024, 1440, 1920, 2560, 3440 px. Git object and content query stamps checked; exact public CMS inputs SHA-256 checked. The 390 px outage screen was rendered and visually inspected. No document-width overflow or browser errors in the tested journeys.
- Five saved identifiers span matched, incomplete, intentionally unmatched and another source family. Explicit directory 503 and a distinct citation 503 remained unavailable, not missing or zero. Browser button retry recovered the exact record, preserved URL/filter/history and focus, and kept the intentionally unmatched fixture unmatched. Verified genuine published zero, CSV fields, guarded unknown filter and browser Back. This is not a test of the production service failing nor of exact restored runtime.
- No new data admitted. Main remains `eeffe3b846d93abdf499d26bb8611025989f4524`. Protected restoration still awaits the skipped [run 50148797391](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50148797391); the original [guarded run 50140153775](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50140153775) failed preparation. The #784 penalty date work and #783 combined queue are untouched. No promoted or deployed change.
