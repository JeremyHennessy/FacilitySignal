"""Read-only #733 hospital enforcement list history browser qualification against sealed public data."""
import json
import os
from pathlib import Path

from scripts import qualify_building_source_row_link_restore as prior

ASSETS = {
    "product/index.html": "8d17197798a99d3f3f85f2005299067ec7abe742b92961e4abb1b9915a0e8004",
    "product/product.js": "d784153227d7339c9842f24ea3b26afbb4f13cde2299cd4c89ed1dec58b68b3b",
}
APP_BLOB = "73763f91e15e7bbd848d3105d6dbde679416ed34"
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
    history = qa["hpt_checks"]
    gate.require([check["width"] for check in history] == gate.WIDTHS
                 and all(check["filtered_action_history"] for check in history),
                 "exact HPT filtered history and exported row at every width")
    path = out / "organization-drillthrough-restored-receipt.json"
    receipt = json.loads(path.read_bytes())
    receipt["reconciled_main"] = "3cbdacd21473f71364bff0edfb5ca0873ed6e5a7"
    receipt["hpt_case_filtered_return"] = {
        str(width): gate.file_sha(app_dir / f"{width}-hpt-case-filtered-return.png")
        for width in gate.WIDTHS
    }
    path.write_text(json.dumps(receipt, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
