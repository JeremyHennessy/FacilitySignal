"""Read-only browser qualification of exact provider CMP evidence (#737)."""
import json
import os
from pathlib import Path

from scripts import qualify_building_source_row_link_restore as prior

APP_BLOB = "a88fc4dd42e54bf12e8f0665e2cfa10762defec6"
WATER_TEST_SHA = "6904119294bc224629cbbcac0830bf3c6210add3fe5cbfe75fbac6be090781d8"
ASSETS = {
    "product/index.html": "4f003be0c1e81041e94edc7d55ebc87e78dd40338a65a9cd708b2f487be7b2d6",
    "product/product.js": "f0d506c21496d30c119ba3b28fc04eca66ae8224947584b90383a07d0cc79607",
}


def verify_provider_captures(gate, app_dir):
    qa = json.loads((app_dir / "report.json").read_bytes())
    checked = qa["cmp_checks"]
    gate.require([record["width"] for record in checked] == gate.WIDTHS
                 and all(record["dossier_notice_parity"] and record["linked_case_parity"]
                         and record["filtered_return_parity"] for record in checked)
                 and [record["width"] for record in checked
                      if record["dossier_notice_unavailable_390"]] == [390],
                 "exact provider reference, CSV, Back and unavailable case at prescribed widths")
    return {str(width): gate.file_sha(app_dir / f"{width}-hpt-dossier-linked-cmp.png")
            for width in gate.WIDTHS}


def main():
    gate = prior.gate
    gate.require(os.environ.get("GITHUB_EVENT_NAME") == "pull_request"
                 and not os.environ.get("AZURE_STORAGE_KEY"), "read-only PR qualification")
    prior.apply_exact_profile()
    gate.APP_BLOB, gate.TEST_SHA, gate.ASSETS = APP_BLOB, WATER_TEST_SHA, ASSETS
    gate.main()
    out = Path(os.environ["RUNNER_TEMP"])
    app = out / "greenfield-product-evidence"
    receipt_path = out / "organization-drillthrough-restored-receipt.json"
    receipt = json.loads(receipt_path.read_bytes())
    receipt["reconciled_main"] = "3cbdacd21473f71364bff0edfb5ca0873ed6e5a7"
    receipt["hospital_dossier_cmp_captures"] = verify_provider_captures(gate, app)
    receipt_path.write_text(json.dumps(receipt, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
