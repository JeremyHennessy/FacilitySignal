"""Read-only #732 hospital case/CMP browser qualification against sealed public data."""
import json
import os
from pathlib import Path

from scripts import qualify_building_source_row_link_restore as prior

ASSETS = {
    "product/index.html": "c91d6649118ee56d8bd7dbd7cdc0046cd89f22a12b793b8cbd6a8135db1b5d9d",
    "product/product.js": "c3934c5b8bd29b3b359bbbe3bdf73b8680b5e0ed7413478b60dc82119509ca08",
}
APP_BLOB = "8fef8f6422333aa7e7ebd652884a71ba4953bef8"
WATER_TEST_SHA = "6904119294bc224629cbbcac0830bf3c6210add3fe5cbfe75fbac6be090781d8"


def main():
    gate = prior.gate
    gate.require(os.environ.get("GITHUB_EVENT_NAME") == "pull_request"
                 and not os.environ.get("AZURE_STORAGE_KEY"), "read-only PR qualification")
    prior.apply_exact_profile()
    gate.APP_BLOB, gate.TEST_SHA, gate.ASSETS = APP_BLOB, WATER_TEST_SHA, ASSETS
    gate.main()
    out = Path(os.environ["RUNNER_TEMP"])
    app_dir = out / "greenfield-product-evidence"
    qa = json.loads((app_dir / "report.json").read_bytes())
    tested = qa["cmp_checks"]
    gate.require([check["width"] for check in tested] == gate.WIDTHS
                 and all(check["linked_case_parity"] and check["filtered_return_parity"] for check in tested),
                 "linked case notice and original CMP filter/export parity at every width")
    path = out / "organization-drillthrough-restored-receipt.json"
    receipt = json.loads(path.read_bytes())
    receipt["reconciled_main"] = "edb386870110d6a1005e59b00e1a3d061cc903ef"
    receipt["hpt_case_linked_cmp"] = {
        str(width): gate.file_sha(app_dir / f"{width}-hpt-case-linked-cmp.png")
        for width in gate.WIDTHS
    }
    path.write_text(json.dumps(receipt, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
