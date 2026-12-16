"""Read-only browser qualification of hospital evidence continuity (#739)."""
import json
import os
from pathlib import Path

from scripts import qualify_building_source_row_link_restore as prior

APP_BLOB = "153206e6c1e982fb424d16a0ce0c7f831bc53909"
WATER_TEST_SHA = "6904119294bc224629cbbcac0830bf3c6210add3fe5cbfe75fbac6be090781d8"
ASSETS = {
    "product/index.html": "c4c516ecaf43c481d9a81854474706a5571419e5b30e220685428d0349468fd7",
    "product/product.js": "fc59de7cf7d583fca8d8d721844b64beccb50386a44138b9b65f0d153f01f52a",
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
    history = qa["hpt_checks"]
    gate.require([check["width"] for check in history] == gate.WIDTHS
                 and all(check["filtered_action_history"] for check in history),
                 "exact HPT filtered history and exported row at every width")
    hospital = qa["hospital_general_checks"]
    gate.require([item["width"] for item in hospital] == gate.WIDTHS
                 and [item["width"] for item in hospital if item["bounded_mo_503_recovery"]] == [1440],
                 "candidate exercised exact successful and fail-closed Missouri 503 behavior")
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
    receipt["hpt_case_filtered_return"] = {
        str(width): gate.file_sha(app / f"{width}-hpt-case-filtered-return.png")
        for width in gate.WIDTHS
    }
    receipt["pinned_mo_quality_recovery"] = gate.file_sha(
        app / "1440-hospital-quality-missouri-503-recovery.png"
    )
    receipt_path.write_text(json.dumps(receipt, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
