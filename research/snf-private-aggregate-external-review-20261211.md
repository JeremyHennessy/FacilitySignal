# Independent reviewer for the isolated nursing cost-report qualification

The [exact public release acceptance](https://github.com/JeremyHennessy/FacilitySignal/pull/650#issuecomment-7635123960) passed for `b03ec1736483eaea2c461ffabc594d0fa2b35d0b`. That release is inactive publicly for these financial fields. Its one authorized private test is the existing owner-dispatched workflow `.github/workflows/snf-private-browser-qualification.yml`, GitHub workflow 450312471, pinned workflow Git blob `df29a55cb5ef80ca7918f645da90e51822df47bb`. This additive offline verifier is **not** a new workflow, alternative launch path, commercial release or permission decision. No report data was read or generated in this work.

The existing workflow checks staged data inside its protected runner. This independent step instead cross-binds the actual owner dispatch, exact main SHA, trusted run and attempt, specific completed job steps, cleanup before upload, exact ZIP digest, and the one allowed aggregate member. This rejects the wrong release or run even when a purported receipt contains a plausible PASS. It refuses unrelated or raw artifact members without extracting anything. It reports fixed rejection codes, not event bodies, and does not use credentials, execute workflow artifacts, interrogate the private runtime, or connect to Azure or CMS.

## Review after the actual owner dispatch

Obtain, separately from the archive, the run record, jobs for that attempt, and the full list of run artifacts directly from the authenticated repository API. Obtain the ZIP via that artifact's official download interface. Do not use metadata embedded in the ZIP as proof. Independently verify current `main` and the pinned workflow blob. This one-time review accepts only attempt 1 of the declared owner dispatch on the exact main. A refused or failed run is not permission to retry, repoint, replace the protected test or serve its data.

```sh
python -m scripts.verify_snf_private_browser_aggregate --run run.json --jobs attempt-jobs.json --artifacts artifacts.json --zip aggregate.zip --main b03ec1736483eaea2c461ffabc594d0fa2b35d0b
```

The first successful scoped aggregate allows a separate review of the still-unresolved public field-use and data-admission requirements. It does not make any private financial file public or enable a product feature. Current actual test execution is unverified and must remain so until there is a genuine owner-run output. No unrelated production scope is in this candidate. Existing PR #665 stays draft and separate.

Tested offline: five independent fixture groups cover the valid exact wire shape, wrong run/owner/branch/attempt, missing or reordered stages, wrong or overbroad artifact, before-cleanup artifacts, digest/ref mismatch, wrong coverage, unapproved serving, duplicate fields and non-JSON input. Test suites are synthetic and contain no private cost-report records.
