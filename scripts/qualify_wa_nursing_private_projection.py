"""R05 exact-edition state institutional ID projection, local qualification only.

No names, contacts, addresses, coordinates, raw responses, or row artifacts
are retained. The temporary SQLite projection is destroyed after verification.
Separate private archival and public reuse decisions are required.
"""
import collections
import hashlib
import json
import pathlib
import re
import sqlite3
import tempfile
import urllib.error
from contextlib import closing
from scripts.probe_wa_dshs_nursing_gis import (
    retrieve, edition, checked_count, CURRENT, ITEM, ContractError,
)
from scripts.probe_wa_dshs_nursing_ccn import directory, DIRECTORY_PATH, DIRECTORY_SHA

PIN = (1794895260829, 1712590578983, 1794895260829)
METADATA_SHA = "6a2a5dcbb01bc23f8c39b780342cb4ebf3dcb3aec434e3b00f9033957d4248ba"
FIELDS = ("OBJECTID", "nf_Loc_Type", "nf_license_num", "nf_fed_provider_num", "Has_reports")
COLS = ("source_oid", "provider_type", "license_literal", "federal_literal", "federal_state", "report_marker", "directory_candidate")
EXPECTED = {"rows": 198, "NF_rows": 195, "IM_rows": 3, "single_directory_candidate": 189,
            "other_format": 4, "missing": 2, "other_provider_type": 3}

def need(ok, label):
    if not ok:
        raise ContractError(label)

def project(value, index, count):
    features = value.get("features")
    need(isinstance(features, list) and not value.get("exceededTransferLimit")
         and len(features) == count and 0 < count <= 250, "projection_count")
    rows = []
    for f in features:
        need(isinstance(f, dict) and set(f) == {"attributes"}, "feature_shape")
        a = f["attributes"]
        need(isinstance(a, dict) and set(a) == set(FIELDS), "field_scope")
        oid, typ, lic, ccn, report = (a[x] for x in FIELDS)
        need(type(oid) is int and oid > 0 and type(lic) is int and 0 < lic <= 32767, "identity_domain")
        need(typ in ("NF", "IM") and report is None, "type_or_report_domain")
        need(ccn is None or isinstance(ccn, str), "federal_domain")
        if ccn in (None, ""):
            state, literal = ("null" if ccn is None else "empty"), None
        elif re.fullmatch(r"[0-9]{6}", ccn):
            state, literal = "six_digit_literal", ccn
        else:
            state, literal = "other_format_omitted", None
        if typ != "NF":
            candidate = "other_provider_type"
        elif state in ("null", "empty"):
            candidate = "missing"
        elif state == "other_format_omitted":
            candidate = "other_format"
        else:
            n = index.get(literal, 0)
            candidate = "single_directory_candidate" if n == 1 else "multiple_directory_candidates" if n > 1 else "no_directory_candidate"
        rows.append((oid, typ, lic, literal, state, report, candidate))
    rows.sort()
    summarize(rows)
    return rows

def summarize(rows):
    need(bool(rows) and len({r[0] for r in rows}) == len(rows)
         and len({r[2] for r in rows}) == len(rows), "duplicate_identity")
    counts = collections.Counter()
    states = collections.Counter()
    for oid, typ, lic, ccn, state, report, candidate in rows:
        need(type(oid) is int and oid > 0 and typ in ("NF", "IM")
             and type(lic) is int and 0 < lic <= 32767 and report is None, "restore_domain")
        need(state in ("null", "empty", "six_digit_literal", "other_format_omitted")
             and ((isinstance(ccn,str) and re.fullmatch(r"[0-9]{6}", ccn)) if state == "six_digit_literal" else ccn is None), "restore_federal")
        allowed = ({"other_provider_type"} if typ == "IM" else
                   {"missing"} if state in ("null","empty") else
                   {"other_format"} if state == "other_format_omitted" else
                   {"single_directory_candidate","multiple_directory_candidates","no_directory_candidate"})
        need(candidate in allowed, "restore_candidate")
        counts["rows"] += 1
        counts[typ+"_rows"] += 1
        counts[candidate] += 1
        states[state] += 1
    return {"counts": dict(sorted(counts.items())), "federal_states": dict(sorted(states.items())),
            "unique_state_license_literals": len(rows),
            "distinct_six_digit_literals": len({r[3] for r in rows if r[3] is not None}),
            "null_report_markers": len(rows),
            "projected_rows_sha256": hashlib.sha256(json.dumps(rows,separators=(",",":"),ensure_ascii=True).encode()).hexdigest()}

def write_and_read(rows, path):
    need(not path.exists(), "fresh_sqlite")
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE observations(source_oid INTEGER PRIMARY KEY, provider_type TEXT NOT NULL, license_literal INTEGER UNIQUE NOT NULL, federal_literal TEXT, federal_state TEXT NOT NULL, report_marker TEXT, directory_candidate TEXT NOT NULL)")
        db.executemany("INSERT INTO observations VALUES(?,?,?,?,?,?,?)", rows)
        db.commit()
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as db:
        need(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "sqlite_integrity")
        need(db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() == [("observations",)], "table_scope")
        need(tuple(r[1] for r in db.execute("PRAGMA table_info(observations)")) == COLS, "column_scope")
        restored = db.execute("SELECT * FROM observations ORDER BY source_oid").fetchall()
    need(restored == rows, "sqlite_parity")
    return summarize(restored)

def qualify(directory_bytes, fetch=retrieve):
    index, _ = directory(directory_bytes)
    evidence = {}
    def call(label, path, params):
        value, receipt = fetch(path, params)
        evidence[label] = receipt
        return value
    before = edition(call("before", "", {"f":"json"}))
    need(before == PIN and evidence["before"]["sha256"] == METADATA_SHA, "prior_edition_changed")
    count = checked_count(call("count", "/query", {"f":"json","where":CURRENT,"returnCountOnly":"true","returnGeometry":"false"}))
    need(count == EXPECTED["rows"], "prior_count_changed")
    value = call("projection", "/query", {"f":"json","where":CURRENT,"returnGeometry":"false",
        "outFields":",".join(FIELDS),"orderByFields":"OBJECTID ASC","resultRecordCount":"250"})
    rows = project(value,index,count)
    need(edition(call("after","",{"f":"json"})) == before and evidence["after"]["sha256"] == evidence["before"]["sha256"], "edition_changed")
    with tempfile.TemporaryDirectory(prefix="wa-nursing-projection-") as td:
        summary = write_and_read(rows,pathlib.Path(td)/"projection.sqlite3")
    need(summary["counts"] == EXPECTED and summary["distinct_six_digit_literals"] == 189, "prior_aggregate_parity")
    return {"status":"PASS","scope":"local_minimal_institutional_projection_only","layer_item":ITEM,
            "edition_milliseconds":list(PIN),"directory_sha256":DIRECTORY_SHA,
            "response_evidence":evidence,"summary":summary,"local_sqlite_readback":"PASS",
            "archive_retained_rows":0,"confirmed_provider_links":0,"confirmed_property_links":0,
            "azure_writes":0,"public_promotion":False,"reuse_review":"pending"}

def main():
    try:
        print(json.dumps(qualify(DIRECTORY_PATH.read_bytes()),sort_keys=True),flush=True)
    except urllib.error.HTTPError as exc:
        print(json.dumps({"status":"STOP","http_status":exc.code}),flush=True)
        return 1
    except (ContractError,urllib.error.URLError,TimeoutError,OSError,sqlite3.Error) as exc:
        print(json.dumps({"status":"STOP","reason":str(exc) if isinstance(exc,ContractError) else "transport_or_sqlite"}),flush=True)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
