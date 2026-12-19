# Shared-address inspections and portfolio penalty dates compose cleanly

2026-12-19T03:22:44.792Z · Offline queue verification. The lead-owned recovery [#771](https://github.com/JeremyHennessy/FacilitySignal/pull/771) and public production were not modified.

| Input | Exact Git revision |
| --- | --- |
| Main / parent of the two separate drafts | `eeffe3b846d93abdf499d26bb8611025989f4524` |
| Combined prior queue [#783](https://github.com/JeremyHennessy/FacilitySignal/pull/783), read-only base | `23bb1eafd6358883a71ca8a4acd1426b0e0f8c9f` |
| Portfolio date candidate [#784](https://github.com/JeremyHennessy/FacilitySignal/pull/784) | `f8583af389d73637c2e329ea69fbb1b32c3b2a77` |
| Shared-address inspections candidate [#785](https://github.com/JeremyHennessy/FacilitySignal/pull/785) | `967c328d1821f93f1bf991faa30e612c98b5e4d8` |

For the seven distinct changed files, reconstructed each of the 14 original GitHub patch hunks at its exact parent line and compared the resulting entire file with the exact draft blob returned by GitHub. On the #783 checkpoint, all 12 substantive hunks had one exact context and applied without fuzz: both product behaviors, the separate testing fixtures and both parts of the shared browser suite. The two JS-stamp lines from the isolated drafts were deliberately not copied. Re-derived one asset stamp from the composed actual bytes with the existing asset writer and reconfirmed using its default read-only validation.

- Composed `product.js` SHA-256 `1f95a9b5bc833e3886cac39d53c83ab52099799e240315a595bb79347b350c47`; stamp `1f95a9b5bc833e388`. Composed `index.html` SHA-256 `e3a888f71c7f6a799371738b7b77a5f166678cd836d976d2c3b7d58554eae55c`; client stylesheet from #783 preserved.
- Composed browser suite SHA-256 `e9914bf99a6913a60c9387422802af5225857bedf7078550199288352f920fad`; shared-address helper `ccd8e3b1a287a644b19221e12654c98434f67e6cf9423297467287c781391934`. Both compile. JS parsing and the existing focused portfolio date renderer test passed, including row inclusion, unknown date mode, CSVs and return context.
- Independently replayed the existing address renderer fixture against the composed JS and seven directory files from accepted Pages artifact 17124439227 (downloaded ZIP SHA-256 `030147e45cca87e29433eb152a00f34afea6032ca6cd989256f8bebc62ed47aa`; each file hash checked against the app's own pins). Matched 48,004 public records, 501 unchanged groups, 805 out-of-rule records, 2,090 exact links and unchanged CSV output. Same address kept separate hospital AK/021311 and nursing AK/025010 records.

No candidate or branch promotion, new source request, Azure modification, physical property inference or protected release attempt. Offline composition is not a rendered browser acceptance: exact #785 [standard CI](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50434004636) passed, [candidate Chromium](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50434004633) was still running at check, and restored runtime skipped. The previous production browser directly served JS stamp `53da047d54cb5b48` and no direct inspection links. The final combined tree is not submitted or deployed.
