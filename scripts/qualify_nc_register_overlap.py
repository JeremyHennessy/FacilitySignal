"""Private, exact NC state-FID overlap between two pinned 2026 registers.
No new publisher requests, retained join rows, public identifiers or property inference.
"""
import json, os, re, sqlite3, tempfile, unittest
from collections import Counter
from contextlib import closing
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DECISION_KEY="nc-con-2026-decisions"
RESPONSE_KEY="nc-con-2026-no-review-exemptions"

def counts(decisions,responses):
    def cohort(rows):
        keys=Counter();missing=0;unresolved=0
        for fid,state in rows:
            if state=="single_six_digit_fid" and isinstance(fid,str) and re.fullmatch(r"[0-9]{6}",fid):
                keys[fid]+=1
            elif state=="missing" and fid is None:missing+=1
            elif state=="unresolved_fid_literal" and fid is None:unresolved+=1
            else:raise ValueError("NC FID state inconsistent")
        return keys,missing,unresolved
    a,am,au=cohort(decisions);b,bm,bu=cohort(responses)
    common=a.keys()&b.keys()
    da=sum(a[k] for k in common);rb=sum(b[k] for k in common)
    if sum(a.values())+am+au!=len(decisions) or sum(b.values())+bm+bu!=len(responses):
        raise ValueError("NC cross-register cardinality")
    return {"decision_rows":len(decisions),"response_rows":len(responses),
            "decision_distinct_valid_fid_literals":len(a),"response_distinct_valid_fid_literals":len(b),
            "shared_exact_state_fid_literals":len(common),
            "decision_rows_with_shared_fid":da,"response_rows_with_shared_fid":rb,
            "decision_only_fid_literals":len(a.keys()-b.keys()),"response_only_fid_literals":len(b.keys()-a.keys()),
            "decision_missing_fid_rows":am,"decision_unresolved_fid_rows":au,
            "response_missing_fid_rows":bm,"response_unresolved_fid_rows":bu,
            "hypothetical_same_fid_observation_pairs":sum(a[k]*b[k] for k in common),
            "confirmed_same_project_links":0,"confirmed_property_links":0,"confirmed_installed_units":0,
            "retained_join_rows":0,"publisher_requests":0,"azure_writes":0,"public_promotion":False}

class Fixture(unittest.TestCase):
    def test_overlap_and_multiplicity(self):
        a=[("000123","single_six_digit_fid"),("000123","single_six_digit_fid"),("000321","single_six_digit_fid")]
        b=[("000123","single_six_digit_fid"),("000456","single_six_digit_fid"),(None,"missing"),(None,"unresolved_fid_literal")]
        v=counts(a,b)
        self.assertEqual((v["shared_exact_state_fid_literals"],v["decision_rows_with_shared_fid"],v["response_rows_with_shared_fid"]),(1,2,1))
        self.assertEqual(v["hypothetical_same_fid_observation_pairs"],2)
        self.assertEqual(v["response_missing_fid_rows"],1)
        self.assertNotIn("000123",json.dumps(v))
        self.assertEqual(v["confirmed_same_project_links"],0)
    def test_leading_zero_not_coerced(self):
        with self.assertRaises(ValueError):counts([("123","single_six_digit_fid")],[])
    def test_missing_not_joined(self):
        v=counts([(None,"missing")],[(None,"missing")])
        self.assertEqual(v["shared_exact_state_fid_literals"],0)
        self.assertEqual(v["hypothetical_same_fid_observation_pairs"],0)

def restore(store,root,proof,module,table):
    from build_combined import require,sha,readonly
    from scripts import azure_source_archive as storage,azure_verified_extension as ext
    pin=proof["receipt"];z=proof["independent_restore"]
    require(z["status"]=="PASS" and z["checksum_files"]==2 and z["public_promotion"] is False,"NC source proof")
    rec=storage.existing(store,pin["key"],pin["source_sha256"])
    require(rec==pin,"NC exact pinned receipt")
    dest=root/table;dest.mkdir(mode=0o700)
    for item in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+item["path"],item,dest/item["path"])
    audit=json.loads((dest/"audit.json").read_text());db=dest/"projection.sqlite3"
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and audit["projection_sha256"]==sha(db),"NC restored source proof")
    n,_=module.recover(db,rec["summary"])
    with closing(readonly(db)) as con:
        rows=con.execute("SELECT fid,fid_state FROM "+table+" ORDER BY source_ordinal").fetchall()
    require(len(rows)==n,"NC recovered row count")
    return rows

def main():
    import azure_national_archive as archive
    from scripts import azure_source_archive as storage,azure_verified_extension as ext
    from scripts import archive_nc_con_decisions as decisions, archive_nc_con_no_review_exemptions as responses
    archive.run_key(os.environ);os.umask(0o077)
    prior=json.loads((ROOT/"research/shared_edition_and_nc_con_recovery_receipts_20261201.json").read_text())["proofs"]
    d=[p for p in prior if p["receipt"]["key"]==DECISION_KEY and p["receipt"]["source_sha256"]=="7f7d5d38f49f253989425f71ba044cd59433d91a07c5c1ca95bb1d1662c15413"]
    r=json.loads((ROOT/"research/nc_con_no_review_exemptions_archive_20261201.json").read_text())
    if len(d)!=1 or r["receipt"]["key"]!=RESPONSE_KEY or r["receipt"]["source_sha256"]!="fb15ee0ca79ee40ad3d0d884707555ef9fb7cf06bf42e125d5fd7a0346635a4b":raise ValueError("NC pinned parent identity")
    store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="nc-register-overlap-") as tmp:
            root=Path(tmp)
            a=restore(store,root,d[0],decisions,"decisions")
            b=restore(store,root,r,responses,"responses")
            result=counts(a,b)
            ext.unchanged(store,national)
        print("FACILITYSIGNAL_NC_REGISTER_OVERLAP",json.dumps({**result,"status":"PASS","parent_checksum_files":4,"scope":"Exact six-digit state FID literal overlap only. Not same project, current operation, physical property, equipment installation or procurement intent."},sort_keys=True))
    finally:store.close()

if __name__=="__main__":main()
