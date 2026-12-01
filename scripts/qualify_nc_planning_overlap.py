"""Compare pinned NC draft planning FID literals with prior CON observations.

Aggregate evidence only: a repeated literal is not a project, property,
provider, procurement, installed capacity, or legal approval match.
No publisher requests, Azure writes, or retained pair rows.
"""
import argparse
import json
import os
import re
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path

import azure_national_archive as archive
from build_combined import require, readonly, sha
from scripts import audit_azure_archive_inventory as inv, azure_verified_extension as ext, azure_source_archive as storage
from scripts import archive_nc_con_decisions as decisions, archive_nc_con_no_review_exemptions as responses, archive_nc_recommended_needs as planning

PINS = {
    decisions.KEY: ("7f7d5d38f49f253989425f71ba044cd59433d91a07c5c1ca95bb1d1662c15413", 121),
    responses.KEY: ("fb15ee0ca79ee40ad3d0d884707555ef9fb7cf06bf42e125d5fd7a0346635a4b", 246),
    planning.KEY: (planning.DIGEST, 96),
}
FID = re.compile(r"[0-9]{6}\Z")


def index(rows):
    """Each row is (ordinal, FID, FID state); preserve row multiplicity."""
    seen = set()
    counts = Counter()
    missing = Counter()
    for ordinal, fid, state in rows:
        require(type(ordinal) is int and ordinal > 0 and ordinal not in seen, "NC planning overlap ordinal")
        seen.add(ordinal)
        if state == "single_six_digit_fid":
            require(isinstance(fid, str) and FID.fullmatch(fid), "NC planning overlap qualified FID")
            counts[fid] += 1
        else:
            require(state in ("missing", "unresolved_fid_literal") and fid is None, "NC planning overlap unqualified FID")
            missing[state] += 1
    require(sum(counts.values()) + sum(missing.values()) == len(rows), "NC planning overlap source partition")
    return counts, missing


def compare(facility, decision_rows, response_rows):
    # Only the facility-grain planning table carries FIDs. Never join area-level needs.
    p = set()
    for fid, count in facility:
        require(isinstance(fid, str) and FID.fullmatch(fid) and fid not in p, "NC planning overlap unique planning FID")
        require(isinstance(count, str) and re.fullmatch(r"[0-9]+", count) and int(count)>0, "NC planning overlap station literal")
        p.add(fid)
    d, dm = index(decision_rows)
    r, rm = index(response_rows)
    pd, pr = p & d.keys(), p & r.keys()
    both = pd & pr
    neither = p - (pd | pr)
    require(len(pd-both) + len(pr-both) + len(both) + len(neither) == len(p), "NC planning overlap planning partition")
    return {
        "planning_facility_rows": len(facility),
        "decision_rows": len(decision_rows),
        "response_rows": len(response_rows),
        "decision_fid_states_unqualified": dict(sorted(dm.items())),
        "response_fid_states_unqualified": dict(sorted(rm.items())),
        "decision_distinct_qualified_fids": len(d),
        "response_distinct_qualified_fids": len(r),
        "planning_fid_partition": {
            "decision_only": len(pd-both), "response_only": len(pr-both),
            "both_prior_registers": len(both), "neither_prior_register": len(neither),
        },
        "decision_observations_with_shared_fid": sum(d[x] for x in pd),
        "response_observations_with_shared_fid": sum(r[x] for x in pr),
        "three_register_distinct_shared_fids": len(both),
        "decision_response_observations_for_three_register_fids": {
            "decision": sum(d[x] for x in both), "response": sum(r[x] for x in both),
        },
        "retained_pair_rows": 0,
        "confirmed_same_projects": 0,
        "confirmed_facility_or_property_links": 0,
        "confirmed_installed_equipment": 0,
        "confirmed_procurement_intent": 0,
        "public_promotion": False,
        "scope": "Exact six-digit state FID literals only; 2027 draft recommendations versus Jan-Oct 2026 decision and response observations. No project or physical-site equivalence. Station quantities remain planning recommendations, not prior activity or installed inventory. Area-grain planning rows excluded from joins.",
    }


def restore(store, national, ledger, root, key):
    digest, count = PINS[key]
    pins = [x for x in ledger["receipts"] if x["key"] == key and x["source_sha256"] == digest]
    require(len(pins) == 1 and pins[0]["observations"] == count, "NC planning overlap parent pin")
    name = storage.prefix_for(key, digest) + "/complete.json"
    rec, receipt_sha, head = ext.read_small(store, name)
    inv.source_matches(rec, pins[0], national)
    root.mkdir(mode=0o700)
    for item in rec["files"]:
        ext.fetch_verified(store, rec["payload_prefix"]+"/"+item["path"], item, root/item["path"])
    db = root/"projection.sqlite3"
    audit = json.loads((root/"audit.json").read_text())
    require(audit["publisher"] == rec["publisher"] and audit["summary"] == rec["summary"] and audit["projection_sha256"] == sha(db), "NC planning overlap restored receipt")
    return db, rec, (name, receipt_sha, head)


def qualify(store, root):
    ledger = json.loads(inv.LEDGER.read_text())
    inv.totals(ledger)
    national = ext.national_manifest(store)
    data = {key: restore(store, national, ledger, root/key, key) for key in PINS}
    pp, prec, _ = data[planning.KEY]
    dp, drec, _ = data[decisions.KEY]
    rp, rrec, _ = data[responses.KEY]
    a, f = planning.restore_projection(pp, prec["summary"])
    dn, _ = decisions.recover(dp, drec["summary"])
    rn, _ = responses.recover(rp, rrec["summary"])
    require((a, f, dn, rn) == (34, 62, 121, 246), "NC planning overlap recovered counts")
    with closing(readonly(pp)) as db:
        p = db.execute("SELECT fid_literal,need_literal FROM facility_recommendations ORDER BY page,table_row").fetchall()
    with closing(readonly(dp)) as db:
        d = db.execute("SELECT source_ordinal,fid,fid_state FROM decisions ORDER BY source_ordinal").fetchall()
    with closing(readonly(rp)) as db:
        r = db.execute("SELECT source_ordinal,fid,fid_state FROM responses ORDER BY source_ordinal").fetchall()
    result = compare(p,d,r)
    for _, _, (name, digest, head) in data.values():
        require(ext.read_small(store,name,digest)[2] == head, "NC planning overlap parent changed")
    ext.unchanged(store,national)
    return {
        "status": "PASS", **result, "excluded_area_recommendations": a,
        "parents": {key: {"source_sha256": PINS[key][0], "completion_receipt_sha256": val[2][1], "observations": PINS[key][1]} for key,val in data.items()},
        "checksum_files": sum(len(x[1]["files"]) for x in data.values()),
        "publisher_downloads": 0, "azure_writes": 0, "national_pointer_unchanged": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    require(not args.receipt.exists() and not args.receipt.is_symlink(), "NC planning overlap receipt exists")
    archive.run_key(os.environ)
    os.umask(0o077)
    store = inv.ReadOnlyAzure(os.environ)
    try:
        with tempfile.TemporaryDirectory(prefix="nc-planning-overlap-") as d:
            result = qualify(store, Path(d))
        with args.receipt.open("xb") as f:
            f.write(archive.encode(result))
        print("FACILITYSIGNAL_NC_PLANNING_OVERLAP_VERIFIED", json.dumps(result, sort_keys=True), flush=True)
    except Exception as e:
        print("FACILITYSIGNAL_NC_PLANNING_OVERLAP_FAILED",type(e).__name__,str(e) if type(e) is ValueError and str(e).startswith("NC planning overlap ") else "",flush=True)
        raise SystemExit(1) from None
    finally:
        store.close()


if __name__ == "__main__":
    main()
