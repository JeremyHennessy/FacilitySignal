"""Read-only #734 pinned Missouri hospital-shard graceful recovery against sealed public data."""
import json
import os
from pathlib import Path

from scripts import qualify_building_source_row_link_restore as prior

ASSETS = {
    "product/index.html": "e10b40ca8de6e73f3ee07400657682cd91db0e142375dab030669b33ed518cb3",
    "product/product.js": "af44e034605b9768604ff5bd4e409541bd422f9aaa68f50e608d5df3a1e318e6",
}
APP_BLOB = "5ea22b2708f41de164bfd7cee421a019c8db86b0"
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
    hospital = qa["hospital_general_checks"]
    gate.require([item["width"] for item in hospital] == gate.WIDTHS
                 and [item["width"] for item in hospital if item["bounded_mo_503_recovery"]] == [1440],
                 "candidate exercised exact successful and fail-closed Missouri 503 behavior")
    path = out / "organization-drillthrough-restored-receipt.json"
    receipt = json.loads(path.read_bytes())
    receipt["reconciled_main"] = "3cbdacd21473f71364bff0edfb5ca0873ed6e5a7"
    receipt["pinned_mo_quality_recovery"] = gate.file_sha(
        app_dir / "1440-hospital-quality-missouri-503-recovery.png"
    )
    path.write_text(json.dumps(receipt, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
