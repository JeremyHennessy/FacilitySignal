"""Exact public-only #726 restoration using the existing full organization gate."""
import os

from scripts import qualify_organization_drillthrough_restore as gate

BASE = "498db93b40cf10d4647fca6dd9e42ea4771cb3cc"
RUN = "49665153897"
TAR = "537d1518a7363f8e926949576901375bde9fe38792c00b007c504b9fe82eed96"
INVENTORY = "a31645d3530bc3c0c5ea87d53722608a0bff890c88408c0ccc7b4deccdba656c"
MARKER = "49ddb591831041b6547d3a5ebd217f0e17662af344776198245a2e4aa3863268"
MANIFEST = "364face0f148846ba23d8aac3f1788db7b2e522c4dd4add57201701f66ffdde9"
APP_BLOB = "fdfb2e351a796fb49f820359382bcdd675534c7d"
WATER_TEST_SHA = "ae2b5f7fed2bdcac321d4b1aa3b854e0238e544bdf6fdbcbfb935b1f56307267"
ASSETS = {
    "product/index.html": "17187415dfc22ba6d7ca3fbe82be56347c7461c83d458299be573fb5e16bc4d5",
    "product/product.js": "6ec6618df3505621dd62238eac714654b07b4f36c966db02a03106af02d761d0",
}


def apply_exact_profile():
    # No edits to the prior profile or its evidence. This selects the separately
    # sealed #724 public input and reviewed #726 bytes in this process only.
    for name in ("BASE", "RUN", "TAR", "INVENTORY", "MARKER", "MANIFEST", "APP_BLOB", "ASSETS"):
        setattr(gate, name, globals()[name])
    gate.TEST_SHA = WATER_TEST_SHA


def main():
    gate.require(os.environ.get("GITHUB_EVENT_NAME") == "pull_request"
                 and not os.environ.get("AZURE_STORAGE_KEY"), "read-only PR qualification")
    apply_exact_profile()
    gate.main()


if __name__ == "__main__":
    main()
