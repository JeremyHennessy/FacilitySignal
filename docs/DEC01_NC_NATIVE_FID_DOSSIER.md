# NC native FID dossier — Dec 1 candidate

Builds on the independently recovered 2027 draft recommendations, 2026 CON decisions and 2026 no-review/exemption responses from PR 304. Restores exact pinned parent receipts and checks payload integrity and source-native row reconciliation.

Authorized local use with existing Azure read access, outside the repository:

```sh
python -m scripts.private_nc_fid_dossier --fid 000001 --receipt /private/research/fid-000001.json
```

The literal is an example, not a verified facility. Output includes each source's edition/receipt and exact qualified literal observations separately. No match is explicitly limited to that selected edition; no zero/current compliance, facility linkage, property title, same project, installation, approval or purchasing assertion. The 34 area recommendations do not enter the FID index. Unknown/malformed source identifiers remain excluded and counted separately. Local output is prohibited in CI or the repository; CI retains aggregate checks only. No Pages data, Azure writes or new publisher acquisition.

This complements the existing provider-key private dossier by preserving a separate NC identity namespace. Candidate unit checks and actual trusted-main archive restoration are required before acceptance.
