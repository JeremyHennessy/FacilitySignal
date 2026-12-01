# ECHO national air emissions: separate publisher bridge to institutional FRS candidates

Official catalog: https://echo.epa.gov/tools/data-downloads (Air Stationary Source Data Downloads; approximately 150 MB, weekly refresh).
Official data element dictionary: https://echo.epa.gov/tools/data-downloads/air-emissions-download-summary.
Catalog download: https://echo.epa.gov/files/echodownloads/POLL_RPT_COMBINED_EMISSIONS.zip.
Reviewed December 1, 2026 UTC.

This is a different source/edition/grain from the raw 2023 NEI facility summary (FS-180); it is not a replacement or an access-denial workaround. The nine documented fields distinguish reporting calendar year, FRS registry ID, program acronym/ID, pollutant name, annual emissions, unit, NEI pollutant class and HAP/VOC indicator. ECHO expresses NEI/TRI/CAMD emissions in pounds and GHG in metric tons CO2 equivalent per year; do not apply ECHO unit rules to the separate NEI CSV, pool programs, or infer annual units from raw native tokens. The EIS program system key is separate from FRS. Program identifiers (notably TRI) may encode address/name fragments; do not retain or emit them without source-specific necessity and screening.

Initial acquisition contract: stable HEAD/range/HEAD, at most 131093 range bytes, 256 MiB declared compressed bound, classic single-disk ZIP, exact documented field membership, no row values or identifiers emitted, no full transfer, no private inputs or Azure. No fallback or retry if publisher denies access or ignores range. This does not qualify data rows or reuse.

Next phase after actual contract: one bounded full edition acquisition, stream and verify CRC and SHA-256, exact FRS registry ID equality to the independently restored 420-record institutional parent, preserve source-reported program/year/pollutant/unit at its native grain; privacy screen, preserve ambiguous candidate status, no inferred physical property, compliance, exposure, installed equipment or ownership. Do not send private identifiers to the publisher. Immutable private receipt and independent restore required before counting retained observations; public redistribution not granted by private recovery.
