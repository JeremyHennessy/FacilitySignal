# FDA MQSA historical notice chronology for review

**FS-011 · evidence branch only · no admission, deployment or certification evaluation.** This additive module connects the already retained historical notice records to a customer-relevant review: see what the publisher reported, group actions by the exact day, preserve every actor and reported subject, and follow the exact FDA notice. It does not establish the order of actions on the same day and does not replace the existing exact event/CSV path.

- **Phelps (NE):** a reported accreditation revocation and a later issuance of an MQSA certificate are separate observations. The July 20, 2023 issuance is not status as of today. The literal name/address CMS match NE:281362 is still a review candidate, not a verified identity.
- **Ochiltree (TX):** the three September 29 actions and the two December 10 actions remain separate even though each group shares a date. TX:451359 is still a review candidate only.
- **New Jersey:** the January 4, 2023 revocation is tied to FDA identifier 247764; the other four selected rows remain at notice scope. Neither an MQSA ID nor a timeline is a CMS facility join.
- **Ste. Genevieve and Palo Pinto:** source cases remain independent of any CMS dossier. The reported accreditation reinstatement for Ste. Genevieve is not a new certificate, and same-day suspension and accreditation revocation in Palo Pinto are separate actions.

## Reproduce and hand off

`node research/test-fda_mqsa_case_review_timeline_20261220.mjs` · 162 exact assertions; 31 events across 26 case-days with 4 same-date groups. Replayed in JS against the exact module and data content; no browser or release claim. Tests include mismatched dossier, duplicate case or event, unapproved surface, distinct source/notice dates, sorting, and preserving rows with equal dates. No new FDA or CMS data was fetched in this slice.

Exact inherited research-checkpoint inputs: [`df811378b7383f94bc15a3cef7bdc3d8ecb9cff8`](https://github.com/JeremyHennessy/FacilitySignal/tree/df811378b7383f94bc15a3cef7bdc3d8ecb9cff8/research).

- `fda_mqsa_notice_event_grain_20261220.json`: Git blob `619de9ce3d5f19d3312d81ab0ddb11e61f0fca8b`
- `fda_mqsa_explicit_event_identity_20261220.json`: Git blob `3adc73e05480af9f37dbf5963581f89d8665c544`
- `fda_mqsa_case_review_csv_20261220.mjs`: Git blob `58a81bba48077e9b92cee9bab55a4a991fbb1f5d`
- `fda_mqsa_explicit_event_identity_20261220.mjs`: Git blob `c9c250fbdb661a1870828ab327b13506deeba30c`
- `fda_mqsa_dossier_review_projection_20261220.mjs`: Git blob `39c2c344ff9c1372693366db5083caa022a9110e`

A public integration still requires separate source/field admission, a verified native identity for any matched dossier, and guarded candidate plus restored/hosted browser checks. Standalone cases must not be hidden behind a fabricated CMS identifier. The current guarded production recovery is unchanged and this package is not queued for it. Main at this review was `eeffe3b846d93abdf499d26bb8611025989f4524`.
