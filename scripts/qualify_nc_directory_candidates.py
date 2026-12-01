"""Read-only NC licensure to federal directory candidate counts.
No row identifiers, addresses, pair rows or capacity values leave private memory.
No provider equivalence, property merge, or public promotion.
"""
import argparse
import json
import os
import tempfile
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

import azure_national_archive as archive
from build_combined import require, readonly, sha
from scripts import audit_azure_archive_inventory as inv, azure_verified_extension as ext, azure_source_archive as storage
from scripts import archive_nc_dhsr_acute_licensure as nc
from scripts.public_identity_candidate_audit import load, complete_address

ROOT = Path(__file__).resolve().parents[1]
DIGEST = "77cdb699da90b135b0ceab5344c208d85bb8c608ff8097c4d377774c0783bacd"
MAX_PAIRS = 100000

def compare(rows, hospital):
    # Directory IDs are source identifiers, not assumed equivalent to NC provider numbers.
    ids = {}
    addresses = defaultdict(list)
    for row in hospital:
        key = row.get("ccn")
        require(isinstance(key,str) and key and key not in ids,"NC directory unique identifier")
        ids[key] = row
        addr = complete_address(row)
        if addr and addr[2] == "NC":
            addresses[addr].append(key)
    c = Counter()
    site_groups = defaultdict(Counter)
    candidates = set()
    source_seen = set()
    matched_source = set()
    matched_dir = set()
    for kind, ordinal, lic, street, city, state, postal, provider, provider_state in rows:
        source = (kind,ordinal)
        require(source not in source_seen and kind in nc.SCHEMA and state == "NC","NC candidate source identity")
        source_seen.add(source)
        addr = complete_address(dict(address=street,city=city,state=state,zip=postal))
        require(addr is not None,"NC candidate incomplete source site")
        site_groups[addr][kind] += 1
        c[kind+"_rows"] += 1
        matches = addresses.get(addr,[])
        c[kind+"_exact_address_records"] += bool(matches)
        c[kind+"_exact_address_pairs"] += len(matches)
        c[kind+"_ambiguous_address_records"] += len(matches)>1
        for key in matches:
            candidates.add((source,key))
            matched_source.add(source)
            matched_dir.add(key)
        if kind != "hospital":
            require(provider is None and provider_state == "not_in_source","NC surgical provider state")
            continue
        c["hospital_provider_"+provider_state] += 1
        if provider_state != "six_digit_source_literal":
            require(provider is None,"NC unqualified provider value")
            continue
        if provider not in ids:
            c["provider_literal_absent"] += 1
            continue
        d = ids[provider]
        if d.get("state") != "NC":
            c["provider_literal_other_state"] += 1
            continue
        c["provider_literal_nc"] += 1
        dest = complete_address(d)
        if dest is None:
            c["provider_literal_nc_address_incomplete"] += 1
        elif dest == addr:
            c["provider_literal_nc_exact_address"] += 1
        else:
            c["provider_literal_nc_address_different"] += 1
        candidates.add((source,provider))
        matched_source.add(source)
        matched_dir.add(provider)
    require(len(candidates)<=MAX_PAIRS,"NC candidate pair cap")
    require(c["hospital_provider_six_digit_source_literal"]==c["provider_literal_absent"]+c["provider_literal_other_state"]+c["provider_literal_nc"],"NC literal partition")
    require(c["provider_literal_nc"]==sum(c["provider_literal_nc_address_"+k] for k in ("incomplete","different"))+c["provider_literal_nc_exact_address"],"NC address partition")
    require(len(candidates)==c["hospital_exact_address_pairs"]+c["ambulatory_surgical_exact_address_pairs"]+c["provider_literal_nc"]-c["provider_literal_nc_exact_address"],"NC pair overlap")
    require(c["hospital_rows"]+c["ambulatory_surgical_rows"]==len(rows),"NC source count")
    return {"source_rows":len(rows),"directory_hospital_rows":len(hospital),
            "counts":dict(sorted(c.items())),
            "exact_source_address_groups":len(site_groups),
            "cross_kind_address_groups":sum(len(g)==2 for g in site_groups.values()),
            "cross_kind_address_pairs":sum(g["hospital"]*g["ambulatory_surgical"] for g in site_groups.values()),
            "candidate_pairs":len(candidates),"source_rows_with_candidate":len(matched_source),
            "directory_rows_with_candidate":len(matched_dir),
            "confirmed_site_links":0,"provider_ccn_equivalence":False,"canonical_merges":0,
            "scope":"Exact literal and full address tuple comparisons, case and whitespace only; no fuzzy normalization, no ZIP truncation, no provider, facility, campus, ownership or property equivalence."}

def qualify(store, root):
    ledger=json.loads(inv.LEDGER.read_text())
    inv.totals(ledger)
    pins=[p for p in ledger["receipts"] if p["key"]==nc.KEY and p["source_sha256"]==DIGEST]
    require(len(pins)==1,"NC candidate missing parent pin")
    national=ext.national_manifest(store)
    name=storage.prefix_for(nc.KEY,DIGEST)+"/complete.json"
    rec,digest,head=ext.read_small(store,name)
    inv.source_matches(rec,pins[0],national)
    for f in rec["files"]:
        ext.fetch_verified(store,rec["payload_prefix"]+"/"+f["path"],f,root/f["path"])
    path=root/"projection.sqlite3"
    audit=json.loads((root/"audit.json").read_text())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and audit["projection_sha256"]==sha(path),"NC candidate restored receipt")
    n,cap=nc.restore_projection(path,rec["summary"])
    packs,dir_pins=load(ROOT)
    with closing(readonly(path)) as db:
        rows=db.execute("SELECT "+",".join(nc.OBS_COLS)+" FROM observations ORDER BY source_kind,source_row").fetchall()
    report=compare(rows,packs["hospital"]["records"])
    require(report["source_rows"]==n and n==pins[0]["observations"] and cap==rec["summary"]["capacity_field_observations"],"NC candidate parent counts")
    require(ext.read_small(store,name,digest)[2]==head,"NC candidate parent changed")
    ext.unchanged(store,national)
    return {"status":"PASS",**report,"source_sha256":DIGEST,"completion_receipt_sha256":digest,
            "hospital_directory_pin":dir_pins["hospital"],"checksum_files":len(rec["files"]),
            "parent_capacity_fields_verified":cap,"publisher_downloads":0,"azure_writes":0,
            "retained_candidate_rows":0,"public_promotion":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt",type=Path,required=True)
    a=p.parse_args()
    require(not a.receipt.exists() and not a.receipt.is_symlink(),"NC candidate receipt exists")
    archive.run_key(os.environ)
    os.umask(0o077)
    store=inv.ReadOnlyAzure(os.environ)
    try:
        with tempfile.TemporaryDirectory(prefix="nc-licensure-candidate-") as d:
            result=qualify(store,Path(d))
        with a.receipt.open("xb") as f:
            f.write(archive.encode(result))
        print("FACILITYSIGNAL_NC_DIRECTORY_CANDIDATES_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        print("FACILITYSIGNAL_NC_DIRECTORY_CANDIDATES_FAILED",type(e).__name__,str(e) if type(e) is ValueError and str(e).startswith("NC candidate ") else "",flush=True)
        raise SystemExit(1) from None
    finally:
        store.close()

if __name__=="__main__":
    main()
