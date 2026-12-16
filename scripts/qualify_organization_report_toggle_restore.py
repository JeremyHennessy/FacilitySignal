"""Read-only #729 browser qualification on the same sealed public data as #728."""
import json
import os
from pathlib import Path

from scripts import qualify_building_source_row_link_restore as prior

ASSETS = {
    "product/index.html": "0a8221ea8a61fd0832a5ab25dc357444b698f3c5e36bfaf2e1f13cda2bfa837c",
    "product/product.js": "9e4fc7f920977657ff4a7efb10b2b30e28071aec174ed54d1e23cf4c821915d9",
}
APP_BLOB = "af82738ab95e86cf6d295369b7765c74adb5fdb0"
RECONCILED_HEAD_BASE = "3960eb539a05a0561c2c7c09d91c3ae8246d4504"


def main():
    gate = prior.gate
    gate.require(os.environ.get("GITHUB_EVENT_NAME") == "pull_request"
                 and not os.environ.get("AZURE_STORAGE_KEY"), "read-only PR qualification")
    # Seal and source inventory are unchanged from #728's read-only restore.
    # Overlay is #728's accepted candidate plus the two #729 route updates.
    prior.apply_exact_profile()
    gate.APP_BLOB = APP_BLOB
    gate.ASSETS = ASSETS
    gate.main()
    out = Path(os.environ["RUNNER_TEMP"])
    path = out / "organization-drillthrough-restored-receipt.json"
    report = json.loads(path.read_bytes())
    report["reconciled_main"] = RECONCILED_HEAD_BASE
    report["independent_reports_captures"] = {
        str(width): gate.file_sha(out / "greenfield-product-evidence" /
                                 f"{width}-organization-independent-report-toggles.png")
        for width in (390, 1440)
    }
    path.write_text(json.dumps(report, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
