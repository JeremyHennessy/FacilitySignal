# Return to the same exact saved fiscal comparison selection

December 21 UTC. **Isolated candidate only**, on `review/public-qcor-exact-observations-20261221`. Not a restored-runtime or production-release acceptance.

## Observed defect and change

In exact parent `bbe4dc2257d4eaf56dc15d9f4ec7fe61f9dc0b7a`, browser selection of a matched CMS-2540-10 report group and two reports opened the correct shareable comparison, but Browser Back to that saved-provider report reset both the group and choices. [Baseline reproduction](../scripts/reproduce_portfolio_fiscal_selection_loss_20261221.cjs) proves this on approved public records. This is a defect in the isolated work queue, not a claim that the latest hosted release has this exact workflow.

Runtime `39ba8cc4853469579479c002192d740b220e13c0` remembers one selection in the current browser tab only, scoped to the exact fiscal evidence route. It restores only a known same-form/date group and exact provider-plus-report identities independently reverified in the currently loaded public sources; removed/stale records cannot be selected again by restoration. Selecting a different scope does not inherit another scope's choices. Exact individual report links preserve the return route. The unchanged existing shareable comparison is generated only on affirmative button click and keeps its original public evidence rules and four-provider limit. No server storage, credentials, source-admission edits, or replacement records.

## Verification

- [Exact runtime browser replay](../scripts/check_portfolio_fiscal_selection_return_20261221.cjs) passed at 360, 390, 768, 1024, 1440, 1920, 2560, 3440 px against the pinned public directory and fiscal data; mobile screenshot at 390 px inspected. Browser Back restored exact checked IDs at all widths. Selected cases also verified Forward to the identical comparison, opening an individual exact report and returning, reload, different-scope isolation, four-provider cap, and removal from the saved portfolio.
- Public nursing report keys independently pinned for exact Wisconsin FY2024 dates: 525462/1421050, 525333/1422896, 525560/1422924, 525108/1424710, 525274/1424718. The absent/changed identity, malformed session JSON, disabled session writes, and uniform 503 report-source states are checked separately. No desktop console errors or global overflow recorded.
- Hosted product assets independently read back unchanged; HTML blob `32dde5b4caa672266cdfb9025416a8b6a8f99535`. Main remains `eeffe3b846d93abdf499d26bb8611025989f4524`. The skipped [protected prerequisite](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50148797391) and failed [guarded preparation](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50140153775) are unchanged. No workflow dispatched, restored runtime admitted or deployed change. #790 fiscal survey-link portability and #783 combined work remain outside this patch.
