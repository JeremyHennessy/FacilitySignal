"""Read-only, receipt-pinned ASC NPI and CMS update-narrative qualification.

Only fixed-vocabulary aggregate counts leave the trusted runner. No raw values,
identifier lists, row-level associations, public projection, or Azure writes.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit

import azure_national_archive as a
from build_combined import require, readonly, sha, check_integrity
from scripts import archive_cms_hospital_reference_hcahps as h
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts.archive_pecos_nppes_candidates import NPPES_PIN, NPPES_DB_PIN, npi_valid

ROOT = Path(__file__).resolve().parents[1]
PIN_BLOB = "be721a3c300aa57c77a2edbee8608f9854c917cf"
ASC = "catalog-asc-quality-facility"
UPDATES = "catalog-data-updates"
EXPECTED = {ASC: (5786, 47), UPDATES: (1305, 4)}
MISSING = {"blank", "not_available", "not_applicable", "suppressed", "publisher_na_literal"}
PATTERNS = {
    "email_shape": r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
    "phone_shape": r"(?<!\d)(?:\+?1[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?!\d)",
    "ssn_shape": r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)",
    "ten_digit_shape": r"(?<!\d)\d{10}(?!\d)",
    "url_shape": r"(?i)\b(?:https?://|www\.)",
    "markup_shape": r"<[^>]+>",
    "multiline": r"[\r\n]",
}
def npi_state(value):
    v = value.strip()
    state = h.state_of(v)
    if v.casefold() == "n/a":
        return "publisher_na_literal"
    if state in MISSING:
        return state
    if npi_valid(v):
        return "valid_checksum_single"
    if re.fullmatch(r"[0-9]{10}", v):
        return "ten_digits_invalid_checksum_or_prefix"
    if len(re.findall(r"(?<!\d)\d{10}(?!\d)", v)) > 1:
        return "multiple_ten_digit_tokens"
    return "other_literal"

def asc_profile(rows, lookup):
    counts, regions, associations = Counter(), Counter(), Counter()
    valid = set()
    matched = set()
    key_npis = defaultdict(set)
    npi_keys = defaultdict(set)
    total = 0
    for value, state, key, association in rows:
        total += 1
        associations[association] += 1
        status = npi_state(value)
        counts[status] += 1
        if status != "valid_checksum_single":
            continue
        v = value.strip()
        valid.add(v)
        if key is not None:
            key_npis[key].add(v)
            npi_keys[v].add(key)
        hit = lookup(v)
        if hit is None:
            counts["valid_not_in_pinned_type2"] += 1
            continue
        counts["valid_in_pinned_type2"] += 1
        matched.add(v)
        st = state.strip().upper()
        rg = hit[0]
        regions["unavailable" if not re.fullmatch(r"[A-Z]{2}", st) or not rg else "same" if st == rg else "different"] += 1
    require(sum(v for k,v in counts.items() if k not in ("valid_in_pinned_type2","valid_not_in_pinned_type2")) == total, "ASC row reconciliation")
    require(counts["valid_checksum_single"] == counts["valid_in_pinned_type2"] + counts["valid_not_in_pinned_type2"], "ASC membership reconciliation")
    require(sum(regions.values()) == counts["valid_in_pinned_type2"] and sum(associations.values()) == total, "ASC region and association reconciliation")
    return {"rows": total, "npi_states": dict(counts), "type2_practice_state": dict(regions),
            "distinct_valid_npis": len(valid), "distinct_type2_candidates": len(matched),
            "reported_keys_with_multiple_valid_npis": sum(len(v)>1 for v in key_npis.values()),
            "valid_npis_with_multiple_reported_keys": sum(len(v)>1 for v in npi_keys.values()),
            "association_states": dict(associations),
            "limits": "Exact membership in pinned monthly Type 2 projection only; nonmembership is not evidence of individual status, invalid registration or current operation. No site, hospital, licensing or ownership links."}

def date_class(v):
    v = v.strip()
    if not v:
        return "blank"
    for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            datetime.strptime(v, fmt)
            return "recognized_calendar_date"
        except ValueError:
            pass
    return "other_literal"

def location_class(v):
    v = v.strip()
    if not v:
        return "blank"
    try:
        p = urlsplit(v)
        if p.scheme in ("http", "https") and p.hostname == "data.cms.gov" and not p.username and not p.password:
            return "cms_absolute_url_shape"
        if p.scheme in ("http", "https"):
            return "other_absolute_url_shape"
    except ValueError:
        return "unrecognized_url_shape"
    return "other_literal"

def updates_profile(rows):
    states = [Counter() for _ in range(4)]
    markers, lengths = Counter(), Counter()
    total = 0
    for loc, filename, date, narrative in rows:
        total += 1
        for c,v in zip(states,(loc,filename,date,narrative)):
            c[h.state_of(v)] += 1
        markers["location_" + location_class(loc)] += 1
        markers["date_" + date_class(date)] += 1
        n = len(narrative)
        lengths["empty" if not n else "1_100" if n<=100 else "101_500" if n<=500 else "501_4096"] += 1
        for key,pattern in PATTERNS.items():
            if re.search(pattern,narrative):
                markers[key] += 1
    require(all(sum(c.values()) == total for c in states) and sum(lengths.values()) == total, "update population reconciliation")
    require(sum(v for k,v in markers.items() if k.startswith("location_")) == total and sum(v for k,v in markers.items() if k.startswith("date_")) == total, "update structure reconciliation")
    return {"rows": total, "field_value_states": dict(zip(h.scope(UPDATES)[2],map(dict,states))),
            "narrative_length_bands": dict(lengths), "shape_markers": {k:markers[k] for k in sorted(PATTERNS)},
            "location_and_date_states": {k:v for k,v in markers.items() if k not in PATTERNS},
            "limits": "Aggregate screening signals only; not a proof of privacy, narrative accuracy, public suitability or completeness. No narrative or filename values emitted."}

def pins():
    raw=(ROOT/"research/cms_hospital_catalog_receipts_20261202.json").read_bytes()
    require(hashlib.sha1(b"blob "+str(len(raw)).encode("ascii")+b"\0"+raw).hexdigest()==PIN_BLOB,"receipt Git blob")
    p=json.loads(raw)
    require(p["workflow_run"]==46966767560 and p["receipt_zip_hashes_verified"] is True and p["exact_archive_readback_receipts_equal"] is True and p["publisher_downloads_readback"]==0 and p["independent_sqlite_reconciliation"] is True and p["public_promotion"] is False,"receipt provenance")
    for k,(n,c) in EXPECTED.items():
        d=p["datasets"][k]
        require((d["rows"],d["columns"],d["private_exact_fields"])==(n,c,c) and d["public_fields"] is None,"held field scope")
    return {k:p["datasets"][k] for k in EXPECTED}

def run(store,national,root,which,p):
    rec=h.restore(store,national,which,p["source"],root,set())
    require(rec["summary"]["projected_rows_sha256"]==p["literal"] and {f["path"]:f["sha256"] for f in rec["files"]}=={"projection.sqlite3":p["db"],"audit.json":p["audit"]},"exact archived payload pins")
    dbpath=root/"restored.sqlite3"
    with closing(readonly(dbpath)) as db:
        if which==ASC:
            prefix=storage.prefix_for("nppes-monthly",NPPES_PIN)
            nrec,_,_=ext.read_small(store,prefix+"/complete.json")
            require(nrec["domain"]=="FACILITYSIGNAL_PRIVATE_SOURCE" and nrec["status"]=="COMPLETE" and nrec["source_sha256"]==NPPES_PIN and nrec["key"]=="nppes-monthly" and nrec["base_receipt_sha256"]==national["receipt_sha256"] and nrec["summary"]["organization_observations"]==1990237,"NPPES monthly lineage")
            pin=next(x for x in nrec["files"] if x["path"]=="projection.sqlite3")
            require(pin["sha256"]==NPPES_DB_PIN and 0<pin["bytes"]<=storage.MAX_DB,"NPPES DB pin")
            registry=root/"nppes.sqlite3"
            ext.fetch_verified(store,prefix+"/files/projection.sqlite3",pin,registry)
            with closing(readonly(registry)) as reg:
                check_integrity(reg)
                require(reg.execute("SELECT count(*) FROM organization_fields").fetchone()[0]==1990237,"NPPES population")
                fields=h.scope(which)[2]
                def rows():
                    for row in h.table_read(db):
                        v=h.validate_row(which,row,set())
                        yield v[fields.index("NPI")],v[fields.index("State")],(row[3],row[4]) if row[3] else None,row[5]
                profile=asc_profile(rows(),lambda v:reg.execute("SELECT practice_state FROM organization_fields WHERE npi=?",(v,)).fetchone())
            require(sha(registry)==NPPES_DB_PIN,"NPPES read-only parity")
            require(profile["association_states"]==p["association_states"],"ASC association pins")
        else:
            profile=updates_profile(h.validate_row(which,row,set()) for row in h.table_read(db))
    require(profile["rows"]==p["rows"] and sha(dbpath)==p["db"],"held source population and read-only parity")
    ext.unchanged(store,national)
    return {"status":"PASS","dataset":which,"source_sha256":p["source"],"projection_sha256":p["db"],
            "literal_sha256":p["literal"],"profile":profile,"publisher_downloads":0,"azure_writes":0,
            "public_promotion":False,"hold_lifted":False,
            "nppes_monthly_projection_sha256":NPPES_DB_PIN if which==ASC else None}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",choices=tuple(EXPECTED),required=True)
    p.add_argument("--receipt",type=Path,required=True)
    args=p.parse_args()
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),"fresh isolated receipt")
        pin=pins()[args.dataset]
        a.run_key(os.environ)
        os.umask(0o077)
        store=storage.SourceAzure(os.environ)
        try:
            store.private()
            national=storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="cms-held-field-") as td:
                result=run(store,national,Path(td),args.dataset,pin)
        finally:
            store.close()
        with args.receipt.open("xb") as f:
            f.write(a.encode(result))
        print("CMS_HELD_FIELD_QUALIFICATION",json.dumps(result,sort_keys=True),flush=True)
    except Exception as error:
        import traceback
        locations=[{"function":f.name,"line":f.lineno,"file":Path(f.filename).name} for f in traceback.extract_tb(error.__traceback__)[-8:]]
        p.exit(1,"Held-field qualification stopped: "+json.dumps({"type":type(error).__name__,"locations":locations})+"; no source literals emitted.\n")

if __name__=="__main__":
    main()
