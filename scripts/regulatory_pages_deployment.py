"""Prepare and verify a public provenance marker for a scoped Blob-derived runtime.

No settings mutation, private URLs, credentials, or publisher access.
The marker is added only to the verified build tree, never the branch mirror.
"""
import argparse
import hashlib
import json
import os
import re
import time
from pathlib import Path
from urllib.request import Request, urlopen

from build_combined import require, sha
from scripts import build_regulatory_pages_bundle as bundle
from scripts import snf_public_admission as snf
from scripts import nursing_role_admission as counts
from scripts import hospital_property_admission as property_release
from scripts import hospital_detail_admission as fiscal
from scripts import nursing_citation_admission as citations
from scripts import snf_expense_admission as expenses
from scripts import institutional_refresh_admission as refresh
from scripts import water_admission as water
from scripts import federal_context_admission as federal
from scripts import water_history_admission as history

MARKER = "regulatory-delivery.json"
URL = "https://jeremyhennessy.github.io/FacilitySignal/"
HASH = r"[a-f0-9]{64}"


def prepare(root, manifest, commit, run, attempt):
    require(re.fullmatch(r"[a-f0-9]{40}", commit) is not None
            and re.fullmatch(r"[1-9][0-9]*", run) is not None
            and re.fullmatch(r"[1-9][0-9]*", attempt) is not None, "build lineage")
    m = bundle.verify(root, manifest)
    if any(r["path"].startswith(("web/cms-qcor-hospice/","web/cms-qcor-hha-factual/")) for r in m["files"]):
        live_manifest_pins(m)
    require(re.fullmatch(HASH, m["release"]) is not None and re.fullmatch(HASH, m["receipt_sha256"]) is not None, "release pin")
    doc = {"format_version": 1, "scope": "Verified public delivery bundle; regulatory and provider-information source observations may overlap.",
           "release_sha256": m["release"], "receipt_sha256": m["receipt_sha256"],
           "runtime_manifest_sha256": sha(manifest), "regulatory_files": m["regulatory_files"],
           "runtime_files_excluding_marker": m["runtime_files"],
           "source_observations": m["source_observations"],
           "source_commit": commit, "workflow_run": run, "workflow_attempt": attempt}
    if snf.check_manifest(m):
        snf.validate_public_bytes((root / snf.PATH).read_bytes())
        doc["snf_puf"] = m["snf_puf"]
    if counts.check_manifest(m):
        counts.delivery.validate((root / counts.PATH).read_bytes())
        doc["nursing_roles"] = m["nursing_roles"]
    if property_release.check_manifest(m):
        property_release.validate((root / property_release.PATH).read_bytes())
        doc["hospital_property"] = m["hospital_property"]
    if fiscal.check_manifest(m):
        for i, entry in enumerate(fiscal.FILES):
            fiscal.validate((root/entry["path"]).read_bytes(), i)
        doc["hospital_detail"] = m["hospital_detail"]
    if citations.check_manifest(m):
        citations.validate((root / citations.PATH).read_bytes())
        doc["nursing_original"] = m["nursing_original"]
    if expenses.check_manifest(m):
        expenses.validate((root / expenses.PATH).read_bytes())
        doc["snf_statement"] = m["snf_statement"]
    if water.check_manifest(m):
        water.validate((root / water.PATH).read_bytes())
        doc["water_evidence"] = m["water_evidence"]
    if federal.check_manifest(m):
        federal.validate((root / federal.PATH).read_bytes())
        doc["federal_context"] = m["federal_context"]
    if history.check_manifest(m):
        doc["water_history"] = m["water_history"]
    if refresh.check_manifest(m):
        refresh.validate((root/refresh.PATH).read_bytes())
        doc["institutional_refresh"] = m["institutional_refresh"]
    target = root / MARKER
    with target.open("xb") as out:
        out.write(bundle.blob.a.encode(doc))
    verify_prepared(root, manifest, sha(target))
    return doc, sha(target)


def verify_prepared(root, manifest, marker_sha):
    require(re.fullmatch(HASH, marker_sha) is not None, "marker pin")
    m = bundle.load(manifest)
    target = root / MARKER
    require(target.is_file() and not target.is_symlink() and sha(target) == marker_sha, "marker bytes")
    doc = bundle.load(target)
    extra = {"snf_puf"} if snf.check_manifest(m) else set()
    require(doc.get("snf_puf") == m.get("snf_puf"), "SNF marker lineage")
    if counts.check_manifest(m):
        extra.add("nursing_roles")
    require(doc.get("nursing_roles") == m.get("nursing_roles"), "organization role marker lineage")
    if property_release.check_manifest(m):
        extra.add("hospital_property")
    require(doc.get("hospital_property") == m.get("hospital_property"), "property marker lineage")
    if fiscal.check_manifest(m):
        extra.add("hospital_detail")
    require(doc.get("hospital_detail") == m.get("hospital_detail"), "fiscal marker lineage")
    if citations.check_manifest(m):
        extra.add("nursing_original")
    require(doc.get("nursing_original") == m.get("nursing_original"), "October citation marker lineage")
    if expenses.check_manifest(m):
        extra.add("snf_statement")
    if water.check_manifest(m):
        extra.add("water_evidence")
    if federal.check_manifest(m):
        extra.add("federal_context")
    if history.check_manifest(m):
        extra.add("water_history")
    if refresh.check_manifest(m):
        extra.add("institutional_refresh")
    require(doc.get("institutional_refresh") == m.get("institutional_refresh"), "property refresh marker")
    require(doc.get("water_history") == m.get("water_history"), "historical water marker")
    require(doc.get("federal_context") == m.get("federal_context"), "federal marker lineage")
    require(doc.get("water_evidence") == m.get("water_evidence"), "water marker lineage")
    require(doc.get("snf_statement") == m.get("snf_statement"), "nursing expense marker lineage")
    require(set(doc) == extra | {"format_version", "scope", "release_sha256", "receipt_sha256",
                        "runtime_manifest_sha256", "regulatory_files", "runtime_files_excluding_marker",
                        "source_observations", "source_commit", "workflow_run", "workflow_attempt"}, "marker scope")
    require(doc["format_version"] == 1 and doc["runtime_manifest_sha256"] == sha(manifest)
            and doc["release_sha256"] == m["release"] and doc["receipt_sha256"] == m["receipt_sha256"]
            and doc["regulatory_files"] == m["regulatory_files"] and doc["source_observations"] == m["source_observations"]
            and doc["runtime_files_excluding_marker"] == m["runtime_files"], "marker lineage")
    require(bundle.inventory(root) == {r["path"] for r in m["files"]} | {MARKER}, "deployment file scope")
    for r in m["files"]:
        require(bundle.record(root / r["path"], r["path"]) == {k: r[k] for k in ("path","bytes","sha256")}, "runtime drift")
    return doc


def live_manifest_pins(m):
    """Require the exact manifest paths, SHA-256 pins and totals of an admitted release."""
    blob = bundle.blob
    approved = (blob.PACKS, blob.five_specs(), blob.all_specs(), blob.seven_specs(),
                blob.eight_specs(), blob.nine_specs(), blob.ten_specs(), blob.eleven_specs(),
                blob.twelve_specs(), blob.thirteen_specs(), blob.fourteen_specs(),
                blob.fifteen_specs(), blob.seventeen_specs(), blob.eighteen_specs(),
                blob.nineteen_specs(), blob.twentytwo_specs(), blob.twentythree_specs())
    pins = [r for r in m["files"] if r["origin"] == "verified-regulatory-blob"
            and r["path"].endswith("/manifest.json")]
    actual = {r["path"]: r["sha256"] for r in pins}
    require(len(actual) == len(pins), "duplicate regulatory manifest")
    if "web/" + blob.HHA_FACTUAL_NAME + "/manifest.json" in actual:
        from scripts import hha_public_admission as admission
        require(m.get("release") == admission.RELEASE and m.get("receipt_sha256") == admission.RECEIPT,
                "exact HHA source-use admission release required")
        admission.validate_pin()
        approved += (blob.twentyfive_private_specs(),)
    elif "web/" + blob.HOSPICE_NAME + "/manifest.json" in actual:
        from scripts import hospice_public_admission as admission
        require(m.get("release") == admission.RELEASE and m.get("receipt_sha256") == admission.RECEIPT,
                "exact public admission release required; private-only pack not served")
        admission.validate_pin()
        approved += (blob.twentyfour_private_specs(),)
    for specs in approved:
        expected = {"web/" + name + "/manifest.json": spec[0] for name, spec in specs.items()}
        if actual == expected:
            require(m["source_observations"] == sum(spec[1] for spec in specs.values())
                    and m["regulatory_files"] == sum(spec[4] + 1 for spec in specs.values()),
                    "live regulatory manifest totals")
            require(all(type(r["bytes"]) is int and 0 < r["bytes"] <= blob.MAX_MANIFEST for r in pins),
                    "live regulatory manifest size bound")
            return pins
    raise ValueError("unqualified live regulatory manifest scope")


def verify_live(marker_sha, manifest_path):
    require(re.fullmatch(HASH, marker_sha) is not None, "marker pin")
    m = bundle.load(manifest_path)
    def get(path, limit):
        req = Request(URL + path, headers={"Accept": "application/json", "Cache-Control": "no-cache"})
        with urlopen(req, timeout=20) as response:
            require(response.geturl() == URL + path and response.status == 200, "unexpected public response")
            data = response.read(limit + 1)
            require(len(data) <= limit, "public byte bound")
            return data
    marker = None
    for _ in range(30):
        try:
            raw = get(MARKER, 65536)
            if hashlib.sha256(raw).hexdigest() == marker_sha:
                marker = bundle.blob.decode(raw)
                break
        except (OSError, ValueError):
            pass
        time.sleep(5)
    require(marker is not None, "ordinary public provenance marker unavailable")
    require(marker["release_sha256"] == m["release"] and marker["runtime_manifest_sha256"] == sha(manifest_path), "live release mismatch")
    admitted = snf.check_manifest(m)
    require(marker.get("snf_puf") == m.get("snf_puf"), "live SNF marker drift")
    if admitted:
        snf.validate_public_bytes(get(snf.PATH, snf.FILE["bytes"]))
    has_roles = counts.check_manifest(m)
    require(marker.get("nursing_roles") == m.get("nursing_roles"), "live role marker drift")
    if has_roles:
        counts.delivery.validate(get(counts.PATH, counts.FILE["bytes"]))
    has_property = property_release.check_manifest(m)
    require(marker.get("hospital_property") == m.get("hospital_property"), "live property marker drift")
    if has_property:
        property_release.validate(get(property_release.PATH, property_release.FILE["bytes"]))
    has_detail = fiscal.check_manifest(m)
    require(marker.get("hospital_detail") == m.get("hospital_detail"), "live fiscal marker drift")
    if has_detail:
        for i, entry in enumerate(fiscal.FILES):
            fiscal.validate(get(entry["path"], entry["bytes"]), i)
    has_citations = citations.check_manifest(m)
    require(marker.get("nursing_original") == m.get("nursing_original"), "live October marker drift")
    if has_citations:
        citations.validate(get(citations.PATH, citations.FILE["bytes"]))
    has_expenses = expenses.check_manifest(m)
    require(marker.get("snf_statement") == m.get("snf_statement"), "live nursing expense marker drift")
    if has_expenses:
        expenses.validate(get(expenses.PATH, expenses.FILE["bytes"]))
    has_water = water.check_manifest(m)
    require(marker.get("water_evidence") == m.get("water_evidence"), "live water marker drift")
    if has_water:
        water.validate(get(water.PATH, water.FILE["bytes"]))
    has_refresh = refresh.check_manifest(m)
    require(marker.get("institutional_refresh") == m.get("institutional_refresh"), "live property refresh marker")
    if has_refresh:
        refresh.validate(get(refresh.PATH, refresh.FILE["bytes"]))
    has_history = history.check_manifest(m)
    require(marker.get("water_history") == m.get("water_history"), "live historical water marker")
    if has_history:
        for entry in history.files():
            payload = get(entry["path"], entry["bytes"])
            require(hashlib.sha256(payload).hexdigest() == entry["sha256"], "live historical water digest")
    has_federal = federal.check_manifest(m)
    require(marker.get("federal_context") == m.get("federal_context"), "live federal marker drift")
    if has_federal:
        federal.validate(get(federal.PATH, federal.FILE["bytes"]))
    pins = live_manifest_pins(m)
    for p in pins:
        raw = get(p["path"], p["bytes"])
        require(len(raw) == p["bytes"] and hashlib.sha256(raw).hexdigest() == p["sha256"], "live regulatory manifest drift")
    return {"status": "PASS", "scope": "ordinary public marker and regulatory manifest bytes; browser gate separate",
            "release": m["release"], "marker_sha256": marker_sha, "manifest_count": len(pins),
            **({"snf_puf": m["snf_puf"]} if admitted else {}),
            **({"nursing_roles": m["nursing_roles"]} if has_roles else {}),
            **({"hospital_detail": m["hospital_detail"]} if has_detail else {}),
            **({"nursing_original": m["nursing_original"]} if has_citations else {}),
            **({"institutional_refresh": m["institutional_refresh"]} if has_refresh else {}),
            **({"water_history": m["water_history"]} if has_history else {}),
            **({"federal_context": m["federal_context"]} if has_federal else {}),
            **({"water_evidence": m["water_evidence"]} if has_water else {}),
            **({"snf_statement": m["snf_statement"]} if has_expenses else {}),
            **({"hospital_property": m["hospital_property"]} if has_property else {})}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("prepare", "verify", "live"))
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--root", type=Path)
    p.add_argument("--marker-sha256")
    args = p.parse_args()
    if args.mode == "prepare":
        require(args.root is not None, "runtime root")
        doc, digest = prepare(args.root, args.manifest, os.environ["GITHUB_SHA"],
                              os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"])
        print("FACILITYSIGNAL_PAGES_PREPARED", json.dumps({"marker_sha256":digest,**doc},sort_keys=True), flush=True)
    elif args.mode == "verify":
        require(args.root is not None and args.marker_sha256 is not None, "verification pins")
        verify_prepared(args.root,args.manifest,args.marker_sha256)
        print("FACILITYSIGNAL_PAGES_PREPARED_RECHECK PASS", flush=True)
    else:
        require(args.marker_sha256 is not None, "live marker pin")
        print("FACILITYSIGNAL_PAGES_LIVE_PROVENANCE",json.dumps(verify_live(args.marker_sha256,args.manifest),sort_keys=True),flush=True)


if __name__ == "__main__":
    main()
