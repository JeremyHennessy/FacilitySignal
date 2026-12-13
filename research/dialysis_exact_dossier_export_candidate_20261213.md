# Exact iQIES dialysis dossier export candidate

**State: locally verified candidate only. No release or new data admission.**  
Base: `b03ec1736483eaea2c461ffabc594d0fa2b35d0b`; existing public Pages acceptance `48865416757`.

The live Birmingham dossier (typed provider `dialysis / AL / 012306`) displayed six **historically approved iQIES stations**, separately from seven stations in the Care Compare directory record, and four historical service flags. Its iQIES card had no export for the exact facility; the existing state-wide research export is preserved unchanged.

This candidate adds one button to download the five already-published iQIES observations for the exact dossier. The CSV preserves leading zeros in the CCN as bytes, exact source category, state, display name, directory edition and hash, iQIES source period and hash, dictionary hash, observation key and the exact public payload hash. Yes, no, numeric values, publisher missing, failed optional source and unlinked identities stay distinct. No matching, inference, ownership or current certification is introduced. It refuses a provider outside its pinned type/state/CCN/edition and does not offer an export when the base pack fails. The public hold on other dialysis datasets and the private financial release reservation remain unchanged.

Evidence:
- Exact connector and live browser baseline. The observed asset SHA-256 for live index is `363580be5e96b17c4959964c46be533df5775c34b219f593c10a69564c83fd52`.
- Local candidate JS syntax, Python browser-test syntax and existing asset stamp passed. Candidate JS SHA-256 `6c17e600d5e08ec7d4ab725376702eeab7b76af81a092495a439b745b6369ba1`.
- [Pinned fixture](verify-exact-dialysis-dossier-export.mjs): all 7,471 directory rows × 5 fields, 2,194 corroborated and 5,277 explicitly unlinked, exact hash lineage, four mismatch refusals, four simulated card clicks and both source failure paths. Run from repo root: `node research/verify-exact-dialysis-dossier-export.mjs`.
- Existing greenfield browser suite now checks the exact download at 390 and 1440 pixels, including a failed home-PD pack. In this local executor the Chromium launcher points to a missing binary; no candidate rendering is claimed from the local fixture. General checkout and exact restored-runtime browser qualification and the existing release/legacy acceptance are separate gates.
- Exact branch readback found an extra character in the initial HTML stamp. The successor pins the official 16-character digest, and the exact-token fixture now rejects a longer prefix match. The JS and public data packs did not change.
- Open regulated evidence slices were reconciled at the file-hunk level. The nursing archive custodian and exact-main owner-only financial qualification were left untouched. No Azure write, private-data read or release dispatch.

Do not promote while the exact-main financial reservation is open. Rebase the exact candidate on the next authorized unreserved main and use the then-current verified restored artifact.
