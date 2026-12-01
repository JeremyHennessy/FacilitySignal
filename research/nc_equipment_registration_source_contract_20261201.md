# NC equipment registration source contract — discovery / documented schema, 2026-12-01

Official catalog: https://info.ncdhhs.gov/dhsr/mfp/data/equipment.html
The catalog labels the newest listed edition 2025 registration/inventory, corresponding to the 2026 forms.
Description: https://info.ncdhhs.gov/dhsr/mfp/data/2026/07-eq_desc.pdf
Relationship diagram (dated 2026-07-06): https://info.ncdhhs.gov/dhsr/mfp/data/2026/08-eq_rel.pdf
Both publisher PDF pages visually inspected. The source is provisional planning data, subject to revision; accuracy is not warranted. Raw ZIP not downloaded; no ingestion or reuse clearance claimed.

The diagram documents eight tables. The following is a proposed private *column* allowlist for future qualification, not an assertion that any row exists or that columns are valid.

| Table | Proposed fields / role |
|---|---|
| tblEquipmentTypes | lngEquipmentTypeID, strEquipmentType, strEquipmentName; source taxonomy |
| tblEquipment | lngEquipmentID, lngProviderID, lngEquipmentTypeID, dtmStartDate, dtmEndDate, strManufacturer, strModelNumber, strCONProjectID, dtmPurchaseDate; date/identity/domain verification required |
| tblSiteData | lngSiteDataID, lngEquipmentID, strSiteAddress, strSiteCity, strSiteST, strZipCode; expressly reported service-site fields, screen sensitive settings and individuals |
| tblProviders | lngProviderID only; source-scoped key, no provider details retained pending privacy review |
| tblLocations | not admitted |
| tblCPTCodes | not admitted |
| tblCPTProcedures | not admitted |
| tblPatientOrigins | excluded entirely |

All serial numbers, personal/contact information, provider names/addresses, CEO and preparer information, owner/certificate-holder text, clinical counts and patient origins excluded. Purchase price withheld pending native financial semantics. No actual row download or public attribution. A mobile unit may have multiple reported service sites; do not equate a site with a property or count service records as equipment. No inferred current operation. Fixed hospital equipment may be reported separately through the hospital renewal process; avoid overlapping counts (https://info.ncdhhs.gov/dhsr/mfp/registrations.html). Next gate: permitted selective table/column extraction with proven edition, no retained raw archive and no unapproved sensitive processing; if source terms or format prevent that, use published aggregate planning tables instead.
