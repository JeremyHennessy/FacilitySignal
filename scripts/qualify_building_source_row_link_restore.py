"""Exact public-only #728 restoration using the existing sealed-runtime gate."""
import os

from scripts import qualify_organization_drillthrough_restore as gate

BASE = "ccaf141538cb5c71936eadf1b250f9700f07f07a"
RUN = "49681155426"
TAR = "944bec73c17959286f3eefc6a546af7303e5ac26e70fa23d9bd8ca5a8de5bbfa"
INVENTORY = "d120cbb2ef43370866421ee0f091363fa3a84d39b20817746dd5e5d3e1bc8030"
MARKER = "070eecc6b2938b57a73cb0d7d97285712e431abc25df2a60c61c742fef56b8ac"
MANIFEST = "90295d9cf01ee0b18c93b4e2e7405484461127dbd95ad8b5a834117eeeceba7e"
APP_BLOB = "fdfb2e351a796fb49f820359382bcdd675534c7d"
WATER_TEST_SHA = "247d98617396390c374dcb9b3fabfe2ddadca089157074896c970330e0a6b2a3"
ASSETS = {
    "product/index.html": "bbadd6d0f9dc26634106f78b050f0912dbcca0fc221529fd60debf4868b0ab56",
    "product/product.js": "565bfe30ad8efd9324f9cedecbed183bf3282a2a217688edc9d1c27f6dff3350",
}


def apply_exact_profile():
    # No edits to the prior profile or its evidence. This selects the separately
    # sealed #726 public input and reviewed #728 bytes in this process only.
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
