# Pennsylvania hospital GIS companion to FS-098 — 2026-12-01

Official annual report catalog: https://www.pa.gov/agencies/health/health-statistics/health-facilities/hospital-reports
Official distribution catalog: https://www.pasda.psu.edu/uci/datasummary.aspx?dataset=909
Layer: https://mapservices.pasda.psu.edu/server/rest/services/pasda/DepHealth/MapServer/6

The catalog identifies 2025 PA DOH hospital geography; the layer name is DOH Hospitals 202511. The description contains an older 2016 update date and 247 historical hospitals, which must not be used as the current count. Geometry CRS is NAD83 (4269); publisher latitude/longitude attribute documentation says WGS84. Retain this distinction. Certainty literals 00 rooftop, 01 street, 04 ZIP centroid, 99 not geocoded are publisher-defined, not independently verified.

Bounded qualification selects only OBJECTID, ID_NUMBER, CERTAINTY, LATITUDE, LONGITUDE, never geometry or executive name/title, contacts, names, addresses or patient data. Count and membership checked; output aggregate domains and response hashes only. No private linkage, public promotion or Azure writes; further reuse clearance and immutable edition evidence required before retention. ID_NUMBER is source-native survey identity, not a CCN or parcel ID.

The annual hospital report catalog documents separate Report 10 CT/MRI scanner quantities, on-site MRI and shared/mobile service, Report 8 catheterization labs, Report 11 operating rooms, Report 16 organizational type, and record-level CSV files from 2020 onward. These report downloads are not yet qualified. Do not infer installed equipment from utilization or group shared/mobile with fixed on-site equipment. Calendar reporting starts 2016; earlier reports use fiscal years.

Web metadata inspected; count query unavailable through browsing interface, not evidence of publisher access denial. Actual candidate workflow qualification is required. No repeat of prior NC or EPA transfers.
