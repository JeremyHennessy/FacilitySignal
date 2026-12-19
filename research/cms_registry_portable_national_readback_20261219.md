# National CMS registry portable evidence replay

On the exact [draft #791](https://github.com/JeremyHennessy/FacilitySignal/pull/791) code `3e1188a294a5afb14e8d38402bf7993586d9ae38`, independently verified all 222 public certification shards from the previously accepted #761 Pages artifact 17124439227. Both archive layers and all 222 raw byte sizes and SHA-256s matched. Manifest `08f95d8bd09de10ec3ddadae458892e91ffa4c5952e40ad68f0aa780c851cb6d` matches the existing application pin and the exact main source. No additional archive or source data was admitted.

| Registry | Shards | Exact source identifiers replayed | No directory candidate |
|---|---:|---:|---:|
| CLIA | 63 | 686,058 | 686,058 |
| iQIES | 108 | 100,334 | 59,313 |
| QIES | 51 | 13,598 | 7,455 |
| Total | 222 | 799,990 | 752,826 |

This counts registry observations across namespaces, not unique operating providers or certified properties. Each candidate helper generated a clean portable URL and parsed it back to the same registry, source digest and original ordinal; each ordinal was independently unique in its own retained namespace and bucket identity was checked. The actual renderer's four sampled CSV downloads preserved all 52 reported field values, including empty fields; the Alabama live comparison remained row 2777 with 13 fields. Sixteen invalid parameter controls refused the request. The offline parser/replay did not involve the browser or assert that all CSVs were clicked, and no claim of current certification is made.

Reproduce against an authorized copy of the above public artifact with `node research/verify_cms_registry_portable_national_20261219.mjs <candidate product/product.js> <restored web/cms-certification>`. The replay asserts the exact candidate digest and manifest. Result is byte-identical between extraction and full pinned product source; JSON digest `f4e13e9db4028e29192e641d31c5ee3db4b55f4b3e634cae9eca80215528f671`. The versioned evidence [receipt](cms_registry_portable_national_readback_20261219.json) separates candidate standard CI passed, seven-width browser in progress, restored workflow skipped and production unchanged. The exact #771 reservation and acceptance requirements are untouched.
