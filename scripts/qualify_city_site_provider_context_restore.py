"""Read-only #730 provider-context browser check with the known public runtime."""
import json
import os
from pathlib import Path
from scripts import qualify_organization_report_toggle_restore as prior

ASSETS = {
    "product/index.html": "2634c268d18c9e80c159733300dcc0b99c52b64eb094be44327b4f63b37f16a8",
    "product/product.js": "98b86f130b96607dffe20aaf0e636c9cf9f9a10508ec33a228fe98c1a7571804",
}
WATER_TEST_SHA = "6904119294bc224629cbbcac0830bf3c6210add3fe5cbfe75fbac6be090781d8"


def main():
    gate = prior.prior.gate
    gate.require(os.environ.get("GITHUB_EVENT_NAME") == "pull_request"
                 and not os.environ.get("AZURE_STORAGE_KEY"), "read-only PR qualification")
    prior.prior.apply_exact_profile()
    gate.APP_BLOB, gate.TEST_SHA, gate.ASSETS = prior.APP_BLOB, WATER_TEST_SHA, ASSETS
    gate.main()
    out = Path(os.environ["RUNNER_TEMP"])
    path = out / "organization-drillthrough-restored-receipt.json"
    receipt = json.loads(path.read_bytes())
    receipt["reconciled_main"] = "2e83e6fc1974d74a03f17017dfc544243d29bf5e"
    receipt["provider_site_scope"] = {
        str(width): gate.file_sha(out / "distribution-date-evidence" /
                                 f"{width}-water-provider-site-scope.png")
        for width in (390, 1440)
    }
    path.write_text(json.dumps(receipt, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
