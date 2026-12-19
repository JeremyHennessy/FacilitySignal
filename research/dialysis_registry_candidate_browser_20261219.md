# Exact #789 dialysis registry packet passes browser tests, not the release gate

Checked 2026-12-19T14:52:33.213Z. Draft [#789](https://github.com/JeremyHennessy/FacilitySignal/pull/789) exact head `5a7fc12fd3d5b743d4329a5ef8b87e442f6123cf`, current main `eeffe3b846d93abdf499d26bb8611025989f4524`. Both [standard CI](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50495391815) and [candidate Chromium](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50495391804/job/155806911154) succeeded. Browser execution was from 13:57 to 14:31 UTC, not a hosted deploy or guarded qualification.

## Rendered candidate evidence

The independently downloaded [workflow evidence ZIP](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50495391804/artifacts/17314765197) is 192,837,137 bytes, SHA-256 `063ba522b5dd8ed16d41c9aa10a438f859ca17d5ca3afcbec55cd65b6562fcc7`; inner `report.json` SHA-256 `219c91231aa2c010a4c8c256dac293a2a4394d9f438da8b5e5435320d1b71195`. At 390, 768, 1024, 1440, 1920, 2560 and 3440 px, the Alabama CCN 012306 keyboard download matched five historical service rows and twelve exact historical registry observations (17 total) with pinned dates, source hash, separate provenance and correct missing-home-training behavior. Corresponding edge cases at 390 and 1440 additionally verified the registry link/Back, warm tracked URL, refusal of the same CCN under the wrong state, failed registry isolation and failed service pack refusal. These heavier controls were not claimed at the five other widths.

Read both actual candidate captures: near the historical service table the mobile action wraps cleanly, the desktop action and exact registry link remain visible at the same panel, and keyboard focus is visible. The note distinguishes same-edition evidence from current certification, compliance, service or property identity. The mobile screenshot is a scrolled section crop, not a claim that the entire page was visually inspected at all sizes.
- 390 px screenshot SHA-256 `f638cac35466cca7d08e9a4cb784f87dfd0e35db5b836379a8fbcfc7e3acbc52`.
- 1440 px screenshot SHA-256 `d95acff84d0e9db7120baab5f9a323d604cea77bada160a42013ab0e481a34b3`.

## Actual production boundary and next action

The [live Alabama dossier](https://jeremyhennessy.github.io/FacilitySignal/product/#facility?source=dialysis&state=AL&ccn=012306) independently rendered its existing iQIES service-only download, and had **no integrated packet button**. [Restored-runtime run](https://github.com/JeremyHennessy/FacilitySignal/actions/runs/50495391836) skipped the protected qualify job. The separate candidate workflow's public preview step also skipped on the draft. The guarded release #771, Azure, data admission and production are unchanged. The next acceptance step for #789 belongs to the existing queue after the release reservation is resolved, with exact restored-runtime acceptance and hosted check; do not merge on ordinary Chromium evidence alone.
