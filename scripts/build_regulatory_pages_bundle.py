"""R01: build an explicit, browser-testable Pages candidate from the verified Blob release.

The qualified regulatory roots come only from the restored Blob tree, never the checkout
mirror. Compare every restored file with the approved mirror during migration.
Other already-approved public dependencies remain unchanged. No deployment.
"""
import argparse
import json
import shutil
from pathlib import Path

from build_combined import require, sha
from scripts import regulatory_blob_delivery as blob
from scripts.build_pages_bundle_from_blob import record, inventory

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "research/regulatory_blob_delivery_receipt_20261201.json"
EMTALA_PIN = ROOT / "research/regulatory_blob_delivery_emtala_receipt_20261201.json"
HPT_PIN = ROOT / "research/regulatory_blob_delivery_hpt_receipt_20261201.json"
CMP_PIN = ROOT / "research/regulatory_blob_delivery_cmp_receipt_20261201.json"
PUBLIC_NOTICE_PIN = ROOT / "research/regulatory_blob_delivery_public_notice_receipt_20261202.json"
OPO_PIN = ROOT / "research/regulatory_blob_delivery_opo_receipt_20261202.json"
CAH_PIN = ROOT / "research/regulatory_blob_delivery_cah_receipt_20261202.json"
GENERAL_PIN = ROOT / "research/cms_hospital_general_blob_delivery_receipt_20261202.json"
HCAHPS_PIN = ROOT / "research/cms_hospital_hcahps_blob_delivery_receipt_20261202.json"
CLINICAL_PIN = ROOT / "research/cms_hospital_clinical_blob_delivery_receipt_20261202.json"
OAS_PIN = ROOT / "research/cms_hospital_oas_blob_delivery_receipt_20261202.json"
PAYMENT_PIN = ROOT / "research/cms_hospital_payment_blob_delivery_receipt_20261202.json"
ADDITIONAL_QUALITY_PIN = ROOT / "research/cms_hospital_additional_quality_blob_delivery_receipt_20261202.json"
CATALOG_PIN = ROOT / "research/cms_hospital_catalog_blob_delivery_receipt_20261202.json"
ASC_FACTUAL_PIN = ROOT / "research/cms_hospital_asc_factual_blob_delivery_receipt_20261203.json"
FINAL_CATALOG_PIN = ROOT / "research/cms_hospital_final_catalog_blob_delivery_receipt_20261203.json"
CLIA_PIN = ROOT / "research/qcor_clia_blob_delivery_receipt_20261203.json"
HOSPICE_PIN = ROOT / "research/qcor_hospice_private_delivery_receipt_20261204.json"
HHA_PIN = ROOT / "research/qcor_hha_private_delivery_receipt_20261204.json"


def edition_pin(edition):
    require(edition in ("initial", "emtala", "hpt", "cmp", "public-notice", "opo", "cah", "hospital-general", "hospital-hcahps", "hospital-clinical", "hospital-oas", "hospital-payment", "hospital-additional-quality", "hospital-catalog", "hospital-asc-factual", "hospital-final-catalog", "clia", "hospice", "hha-factual"), "unqualified release edition")
    return {"initial": PIN, "emtala": EMTALA_PIN, "hpt": HPT_PIN, "cmp": CMP_PIN, "public-notice": PUBLIC_NOTICE_PIN, "opo": OPO_PIN, "cah": CAH_PIN, "hospital-general": GENERAL_PIN, "hospital-hcahps": HCAHPS_PIN, "hospital-clinical": CLINICAL_PIN, "hospital-oas": OAS_PIN, "hospital-payment": PAYMENT_PIN, "hospital-additional-quality": ADDITIONAL_QUALITY_PIN, "hospital-catalog": CATALOG_PIN, "hospital-asc-factual": ASC_FACTUAL_PIN, "hospital-final-catalog": FINAL_CATALOG_PIN, "clia": CLIA_PIN, "hospice": HOSPICE_PIN, "hha-factual": HHA_PIN}[edition]
APP = {"index.html", "web/pages.js", "web/pages.css",
       "product/index.html", "product/product.css", "product/client.css", "product/product.js"}
DATA = {"web/" + k + ".json" for k in (
    "dialysis-home-pd-evidence", "dialysis-service-evidence", "fema-county-reference",
    "hha-service-evidence", "home-health-service-zip-counts", "hospice-service-zip-counts",
    "hospice-service-zip-pilot-receipt", "institutional-evidence", "institutional-evidence-manifest",
    "market-boundaries", "market-summary", "nursing-chain-evidence", "nursing-cycle1-fire-summary",
    "product-source-register-20261201", "public-intelligence", "vha-op22-coverage")}
DATA |= {"web/public-directory/" + k + ".json" for k in (
    "manifest", "dialysis", "home-health", "hospice", "hospital", "long-term-hospital",
    "nursing-fire", "nursing-health", "nursing", "rehabilitation")}
DATA |= {"web/hcris-capacity/hospital.json", "web/hcris-capacity/snf.json"}
METADATA = {"research/snapshot_release_20261125.json", "research/facilitysignal_source_register_v0.2.json",
            "research/coverage_status.json", "research/procurement_awards_audit_20261126.json"}
STATIC = APP | DATA | METADATA


def load(path):
    require(path.is_file() and not path.is_symlink(), "regular evidence file")
    return blob.decode(path.read_bytes())


def validate_asc_factual_pin(pin):
    require(pin["status"] == "PASS" and pin["public_promotion"] is False
            and pin["live_acceptance"] is False
            and all(pin[k] is True for k in ("independent_artifact_byte_rehash",
                "independent_receipt_shared_field_parity", "independent_nested_receipt_hash",
                "independent_inventory_reconciliation", "independent_prior_zip_map_equality",
                "prior_eighteen_zip_hashes_unchanged"))
            and pin["packs"] == 19 and pin["shards"] == 3256
            and pin["source_observations"] == 4002387
            and pin["asc_manifest_sha256"] == blob.ASC_FACTUAL_SPEC[0]
            and pin["staged_candidate"] == blob.ASC_FACTUAL_CANDIDATE
            and pin["asc_source_rows"] == 5786 and pin["asc_source_fields"] == 47
            and pin["asc_permitted_fields"] == 46 and pin["withheld_field"] == "NPI"
            and pin["publisher_downloads"] == 0
            and pin["prior_release"] == load(CATALOG_PIN)["release"],
            "independent ASC factual release pin")


def validate_final_catalog_pin(pin):
    final_names = set(blob.FINAL_CANDIDATES)
    require(pin["status"] == "PASS" and pin["public_promotion"] is False
            and pin["live_acceptance"] is False
            and all(pin[k] is True for k in ("independent_artifact_byte_rehash",
                "independent_receipt_shared_field_parity", "independent_nested_receipt_hash",
                "independent_inventory_reconciliation", "independent_prior_zip_map_equality",
                "prior_nineteen_zip_hashes_unchanged"))
            and pin["shared_fields_compared"] == 13
            and pin["packs"] == 22 and pin["shards"] == 3532
            and pin["source_observations"] == 4125625 and pin["payload_files"] == 23
            and pin["final_catalog_dataset_count"] == 12
            and pin["final_catalog_source_rows"] == 123238
            and pin["final_catalog_shards"] == 276
            and pin["final_catalog_permitted_fields"] == 172
            and pin["guard_withheld_metadata_cells"] == 90
            and pin["publisher_blank_locations"] == 1
            and pin["final_manifest_sha256"] == {k: blob.twentytwo_specs()[k][0] for k in final_names}
            and pin["staged_candidates"] == blob.FINAL_CANDIDATES
            and set(pin["final_archives"]) == final_names
            and pin["publisher_downloads"] == 0
            and pin["prior_release"] == load(ASC_FACTUAL_PIN)["release"],
            "independent final catalog release pin")


def validate_clia_pin(pin):
    require(pin["status"] == "PASS" and pin["public_promotion"] is False
            and pin["live_acceptance"] is False
            and all(pin[k] is True for k in ("independent_artifact_byte_rehash",
                "independent_receipt_shared_field_parity", "independent_nested_receipt_hash",
                "independent_inventory_reconciliation", "independent_prior_zip_map_equality",
                "prior_twentytwo_zip_hashes_unchanged"))
            and pin["workflow_run"] == 47186366670 and pin["shared_fields_compared"] == 13
            and pin["packs"] == 23 and pin["shards"] == 3588
            and pin["source_observations"] == 4313268 and pin["payload_files"] == 24
            and pin["payload_bytes"] == 61802467
            and pin["release"] == "63096e0aa8400afe6356c5cd3725c51b22bce55fc38206ccecc988fbe3c949b2"
            and pin["receipt_sha256"] == "568177182b4b627ee7287d6920e0045988769cf337d28a673819d39ea5195f20"
            and pin["clia_source_rows"] == 187643 and pin["clia_shards"] == 56
            and pin["clia_manifest_sha256"] == blob.CLIA_SPEC[0]
            and pin["clia_source_sha256"] == blob.CLIA_SOURCE
            and pin["staged_candidate"] == blob.CLIA_CANDIDATE
            and pin["clia_archive_sha256"] == "9b6b1856a832765878fb176c33ff17e67f650f1d1b53422bb349ede0dda1d497"
            and pin["clia_archive_bytes"] == 2398051
            and pin["publisher_downloads"] == 0
            and pin["prior_release"] == load(FINAL_CATALOG_PIN)["release"],
            "independent CLIA release pin")


def restored_paths(restored, restore_receipt, pin_path=PIN):
    pin, rec = load(pin_path), load(restore_receipt)
    require(rec["status"] == "PASS" and rec["public_promotion"] is False, "restore receipt")
    require(all(rec[k] == pin[k] for k in ("release", "receipt_sha256", "source_observations", "shards")), "verified release identity")
    if pin_path == HHA_PIN:
        from scripts import hha_public_admission as admission
        admission.validate_pin(pin)
    elif pin_path == HOSPICE_PIN:
        from scripts import hospice_public_admission as admission
        admission.validate_pin(pin)
    elif pin_path == CLIA_PIN:
        validate_clia_pin(pin)
    elif pin_path == FINAL_CATALOG_PIN:
        validate_final_catalog_pin(pin)
    elif pin_path == ASC_FACTUAL_PIN:
        validate_asc_factual_pin(pin)
    elif pin_path == CATALOG_PIN:
        require(pin["status"] == "PASS" and pin["public_promotion"] is False
                and all(pin[k] is True for k in ("independent_artifact_byte_rehash",
                    "independent_receipt_shared_field_parity", "independent_nested_receipt_hash",
                    "independent_inventory_reconciliation", "prior_seventeen_zip_hashes_unchanged"))
                and pin["packs"] == 18 and pin["catalog_manifest_sha256"] == blob.CATALOG_SPEC[0],
                "independent catalog release pin")
    else:
        require(pin["independent_restore"]["status"] == "PASS" and all(pin["independent_restore"][k] == pin[k] for k in ("release", "receipt_sha256", "source_observations", "shards")), "independent release pin")
    idx = restored / "regulatory-release-index.json"
    require(idx.is_file() and not idx.is_symlink() and sha(idx) == pin["release"], "restored release index checksum")
    index = load(idx)
    blob.validate_index(index)
    if pin_path == HHA_PIN:
        from scripts import hha_public_admission as admission
        admission.qualify_restored(restored, index, pin)
    elif pin_path == HOSPICE_PIN:
        from scripts import hospice_public_admission as admission
        admission.qualify_restored(restored / "web" / blob.HOSPICE_NAME, index, pin)
    elif pin_path == CLIA_PIN:
        require(set(index["packs"]) == set(blob.twentythree_specs())
                and index["packs"][blob.CLIA_NAME]["archive"]["sha256"] == pin["clia_archive_sha256"]
                and index["packs"][blob.CLIA_NAME]["archive"]["bytes"] == pin["clia_archive_bytes"],
                "exact twenty-third-pack index and archive")
    elif pin_path == FINAL_CATALOG_PIN:
        require(set(index["packs"]) == set(blob.twentytwo_specs())
                and all(index["packs"][name]["archive"]["sha256"] == v["sha256"]
                        and index["packs"][name]["archive"]["bytes"] == v["bytes"]
                        for name, v in pin["final_archives"].items()),
                "exact twenty-second-pack index and archives")
    elif pin_path == ASC_FACTUAL_PIN:
        require(set(index["packs"]) == set(blob.nineteen_specs())
                and index["packs"][blob.ASC_FACTUAL_NAME]["archive"]["sha256"] == pin["asc_pack_sha256"]
                and index["packs"][blob.ASC_FACTUAL_NAME]["archive"]["bytes"] == pin["asc_pack_bytes"],
                "exact nineteenth-pack index and archive")
    require(index["source_observations"] == pin["source_observations"] and index["shards"] == pin["shards"], "restored index totals")
    paths = set()
    for name in sorted(index["packs"]):
        prefix = "web/" + name
        members = blob.members_on_disk(restored / prefix, name)
        paths.update(prefix + "/" + k for k in members)
    require(inventory(restored) == paths | {"regulatory-release-index.json"}, "restore file allowlist")
    require(len(paths) == pin["shards"] + len(index["packs"]), "regulatory file count")
    return pin, paths


def verify(bundle, manifest):
    m = load(manifest)
    require(m["status"] == "STAGED_BLOB_REGULATORY_CANDIDATE" and m["public_promotion"] is False, "bundle receipt")
    from scripts import snf_public_admission as snf
    snf.check_manifest(m)
    from scripts import nursing_role_admission as counts
    counts.check_manifest(m)
    from scripts import hospital_property_admission as property_release
    property_release.check_manifest(m)
    from scripts import hospital_detail_admission as detail
    detail.check_manifest(m)
    from scripts import nursing_citation_admission as citations
    citations.check_manifest(m)
    from scripts import snf_expense_admission as expenses
    expenses.check_manifest(m)
    from scripts import water_admission as water
    water.check_manifest(m)
    from scripts import federal_context_admission as federal
    federal.check_manifest(m)
    from scripts import water_history_admission as history
    history.check_manifest(m)
    from scripts import institutional_refresh_admission as refresh
    refresh.check_manifest(m)
    records = m["files"]
    names = {x["path"] for x in records}
    require(len(records) == len(names) == m["runtime_files"] and inventory(bundle) == names, "bundle inventory")
    require(sum(x["bytes"] for x in records) == m["runtime_bytes"], "bundle byte total")
    for x in records:
        require(set(x) == {"path", "bytes", "sha256", "origin"} and x["origin"] in ("verified-regulatory-blob", "approved-checkout", snf.ORIGIN, counts.ORIGIN, property_release.ORIGIN, detail.ORIGIN, citations.ORIGIN, expenses.ORIGIN, water.ORIGIN, federal.ORIGIN, history.ORIGIN, refresh.ORIGIN), "bundle file pin")
        k = x["path"]
        require(record(bundle / k, k) == {j: x[j] for j in ("path", "bytes", "sha256")}, "bundle file drift")
    require(sum(x["origin"] == "verified-regulatory-blob" for x in records) == m["regulatory_files"], "Blob-origin count")
    return m


def build(restored, restore_receipt, out, manifest, root=ROOT, pin_path=PIN, *, admit_snf=False, admit_roles=False, admit_property=False, admit_detail=False, admit_citations=False, admit_expenses=False, admit_water=False, admit_federal=False, admit_history=False, admit_refresh=False):
    require(not out.exists() and not manifest.exists(), "new output required")
    pin, reg = restored_paths(restored, restore_receipt, pin_path)
    require(not reg & STATIC, "runtime scope overlap")
    # During migration the checkout mirror is an independent expected-byte oracle.
    # It never supplies the regulatory bytes to the new runtime bundle.
    for k in sorted(reg):
        direct = (blob.HOSPICE_NAME, blob.HHA_FACTUAL_NAME) if pin_path == HHA_PIN else (blob.HOSPICE_NAME,) if pin_path == HOSPICE_PIN else ()
        direct_name = next((name for name in direct if k.startswith("web/" + name + "/")), None)
        if direct_name:
            # Exact source-use and restored manifest/row checks above replace the Git row mirror.
            require(not (root / "web" / direct_name).exists(), "unexpected direct Blob checkout mirror")
        else:
            require(record(restored / k, k) == record(root / k, k), "approved regulatory mirror differs")
    out.mkdir(parents=True)
    files = []
    for k in sorted(STATIC | reg):
        source = (restored if k in reg else root) / k
        p = record(source, k)
        target = out / k
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        require(record(target, k) == p, "runtime copy drift")
        files.append({**p, "origin": "verified-regulatory-blob" if k in reg else "approved-checkout"})
    result = {"format_version": 1, "status": "STAGED_BLOB_REGULATORY_CANDIDATE",
              "release": pin["release"], "receipt_sha256": pin["receipt_sha256"],
              "source_observations": pin["source_observations"], "regulatory_files": len(reg),
              "runtime_files": len(files), "runtime_bytes": sum(x["bytes"] for x in files),
              "files": files, "public_promotion": False, "azure_writes": 0}
    if admit_snf:
        from scripts import snf_public_admission as snf
        require(pin_path == HHA_PIN, "public SNF requires the qualified 25-pack base")
        snf.append_projection(out, root, result)
    if admit_roles:
        from scripts import nursing_role_admission as counts
        require(admit_snf, "role release must preserve public cost reports")
        counts.append_projection(out, root, result)
    if admit_property:
        from scripts import hospital_property_admission as property_release
        require(admit_roles and admit_snf, "property release requires the verified nursing projections")
        property_release.append_projection(out, root, result)
    if admit_detail:
        from scripts import hospital_detail_admission as detail
        require(admit_property, "fiscal detail requires exact prior property data")
        detail.append_projection(out, root, result)
    if admit_citations:
        from scripts import nursing_citation_admission as citations
        require(admit_detail, "preserve institutional fiscal evidence")
        citations.append_projection(out, root, result)
    if admit_expenses:
        from scripts import snf_expense_admission as expenses
        require(admit_citations, "retain prior regulatory and report evidence")
        expenses.append_projection(out, root, result)
    if admit_water:
        from scripts import water_admission as water
        require(admit_expenses, "retain the verified SNF statement")
        water.append_projection(out, root, result)
    if admit_federal:
        from scripts import federal_context_admission as federal
        require(admit_water, "retain water and building evidence")
        federal.append_projection(out, root, result)
    if admit_history:
        from scripts import water_history_admission as history
        require(admit_federal, "retain national context")
        history.append_projection(out, root, result)
    if admit_refresh:
        from scripts import institutional_refresh_admission as refresh
        require(admit_history, "retain historical water editions")
        refresh.append_projection(out, root, result)
    with manifest.open("xb") as f:
        f.write(blob.a.encode(result))
    verify(out, manifest)
    print("FACILITYSIGNAL_REGULATORY_PAGES_BUNDLE", json.dumps({k: v for k, v in result.items() if k != "files"}, sort_keys=True), flush=True)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--restored", type=Path)
    p.add_argument("--restore-receipt", type=Path)
    p.add_argument("--admit-snf", action="store_true")
    p.add_argument("--admit-roles", action="store_true")
    p.add_argument("--admit-property", action="store_true")
    p.add_argument("--admit-detail", action="store_true")
    p.add_argument("--admit-citations", action="store_true")
    p.add_argument("--admit-expenses", action="store_true")
    p.add_argument("--admit-water", action="store_true")
    p.add_argument("--admit-refresh", action="store_true")
    p.add_argument("--admit-history", action="store_true")
    p.add_argument("--admit-federal", action="store_true")
    p.add_argument("--verify", action="store_true")
    p.add_argument("--edition", choices=("initial", "emtala", "hpt", "cmp", "public-notice", "opo", "cah", "hospital-general", "hospital-hcahps", "hospital-clinical", "hospital-oas", "hospital-payment", "hospital-additional-quality", "hospital-catalog", "hospital-asc-factual", "hospital-final-catalog", "clia", "hospice", "hha-factual"), default="initial")
    args = p.parse_args()
    if args.verify:
        require(args.restored is None and args.restore_receipt is None, "verify only")
        m = verify(args.out, args.manifest)
        if args.admit_snf:
            from scripts import snf_public_admission as snf
            snf.check_manifest(m, required=True)
        if args.admit_roles:
            from scripts import nursing_role_admission as counts
            counts.check_manifest(m, required=True)
        if args.admit_property:
            from scripts import hospital_property_admission as property_release
            property_release.check_manifest(m, required=True)
        if args.admit_detail:
            from scripts import hospital_detail_admission as detail
            detail.check_manifest(m, required=True)
        if args.admit_citations:
            from scripts import nursing_citation_admission as citations
            citations.check_manifest(m, required=True)
        if args.admit_expenses:
            from scripts import snf_expense_admission as expenses
            expenses.check_manifest(m, required=True)
        if args.admit_water:
            from scripts import water_admission as water
            water.check_manifest(m, required=True)
        if args.admit_federal:
            from scripts import federal_context_admission as federal
            federal.check_manifest(m, required=True)
        if args.admit_history:
            from scripts import water_history_admission as history
            history.check_manifest(m, required=True)
        if args.admit_refresh:
            from scripts import institutional_refresh_admission as refresh
            refresh.check_manifest(m, required=True)
        print("FACILITYSIGNAL_REGULATORY_PAGES_BUNDLE_RECHECK PASS")
    else:
        require(args.restored is not None and args.restore_receipt is not None, "Blob restore evidence required")
        build(args.restored, args.restore_receipt, args.out, args.manifest, pin_path=edition_pin(args.edition), admit_snf=args.admit_snf, admit_roles=args.admit_roles, admit_property=args.admit_property, admit_detail=args.admit_detail, admit_citations=args.admit_citations, admit_expenses=args.admit_expenses, admit_water=args.admit_water, admit_federal=args.admit_federal, admit_history=args.admit_history, admit_refresh=args.admit_refresh)


if __name__ == "__main__":
    main()
