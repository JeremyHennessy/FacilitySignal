# Compare historical registry evidence across facilities

2026-12-21 UTC · Isolated product candidate; no protected runner or production deployment.

## User journey

Open a combined facility evidence report. On the prior candidate `c29d739b279b498ffe7c7294203d47e86d8f5609`, the report contains regulatory source entries and facility dossiers but no cross-provider certification registry table. The new optional section loads only when selected. It displays and exports rows only after checking the existing pinned registry edition, exact directory provider, state, provider type and single matching source association. No rows are substituted for missing, unavailable or ambiguous results. The comparison preserves raw historical registry dates and status codes rather than estimating current certification or ownership. The export retains every qualified registry field, directory and registry edition, source ordinal, source hash and manifest hash. The lookup URL opens the existing source-native key lookup, not an immutable record URL. The previous complete combined report CSV remains unchanged. Browser Back returns to the report; the optional registry section starts unloaded again.

## Verification

Actual isolated Chrome using the exact candidate assets and production public source data: widths 360, 390, 768, 1024, 1440, 1920, 2560, 3440 px. Independent manifest, directory and shard hashes and matches: hospital 101304: source row 2420; home-health 103193: source row 71909; hospice 101545: source row 31802. All raw exported fields reproduced those rows. Hospital lookup and Back verified at 390 and 1440 px. Injected HTTP 503 for the hospital registry bucket suppressed only the hospital row and lookup; the other verified sources remained visible and exportable. Retry restored the exact hospital row. The full previous combined CSV was byte-identical at 390 and 1440. No page overflow or JavaScript exceptions observed. No private permissions, sources or release policies changed. JS blob `d7475dc2c37232660296168ac697bcc71e4b07b2`, index blob `e6b60822a3cafd31618aa26fa80232f0b3fc1b66`. [Replay](../scripts/check_combined_facility_historical_registry_20261221.cjs).

Protected main remains `eeffe3b846d93abdf499d26bb8611025989f4524`; this slice is not deployed or restored-runner-qualified.
