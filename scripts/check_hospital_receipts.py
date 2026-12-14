"""Obtain and validate only the three retained GitHub aggregate receipt ZIPs."""
import os
from pathlib import Path
import subprocess
import sys
from scripts import audit_hospital_alpha_recovery as alpha


def main():
    os.umask(0o077)
    folder = Path(sys.argv[1])
    folder.mkdir()
    for artifact in alpha.RECEIPTS:
        with (folder / f"a{artifact}.zip").open("xb") as f:
            subprocess.run(["gh", "api", f"repos/JeremyHennessy/FacilitySignal/actions/artifacts/{artifact}/zip"],
                           stdout=f, check=True, timeout=60)
        alpha.receipt(folder, artifact)
    alpha.reconcile(folder)
    print("HOSPITAL_RECEIPTS_RECONCILED")


if __name__ == "__main__":
    main()
