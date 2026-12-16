"""Read-only #731 CMP filter-context check with an independently sealed public runtime."""
import json
import os
from pathlib import Path

from scripts import qualify_building_source_row_link_restore as prior

ASSETS = {
    "product/index.html": "2aa0b4525271f452f2091ee741fa3e37abd2a80c2da4810076260c1c7661b012",
    "product/product.js": "0a81e7baa23033ae41969813b0aa28cbbb955c801ea1d17ea68b683e97057845",
}
APP_BLOB = "9ab0d1e4813943073044fe8194671ee09da621b7"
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
                 and all(check["filtered_return_parity"] for check in tested),
                 "filtered return and CSV parity at every required width")
    path = out / "organization-drillthrough-restored-receipt.json"
    receipt = json.loads(path.read_bytes())
    receipt["reconciled_main"] = "4ae654512628a9de83abd0a33dc0eb09696e1655"
    receipt["cmp_notice_filtered_return"] = {
        str(width): gate.file_sha(app_dir / f"{width}-cmp-notice-filtered-return.png")
        for width in gate.WIDTHS
    }
    path.write_text(json.dumps(receipt, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
