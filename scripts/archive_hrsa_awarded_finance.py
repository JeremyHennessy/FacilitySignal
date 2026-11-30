"""Exact-edition private extension of FS-061; never a national funding total.

The earlier archived program cohort omits amounts and CCN. This extension
retains cents only for explicitly organizational, valid fiscal-year rows.
Source ordinals refer to the same pinned awarded CSV, not new unique grants.
A CCN is a provider identifier, not a building identifier. Only a unique
same-state CCN plus exact institutional text match becomes a candidate.
No unmatched identifiers, names, contact data, addresses or abstracts are
retained or logged. Public outputs are aggregate counts and checksums only.
"""
import argparse,csv,hashlib,json,os,re,sqlite3,tempfile
from collections import Counter,defaultdict
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path
import azure_national_archive as archive
from build_combined import require,sha,readonly,check_integrity
from scripts import archive_hrsa_grant_cohorts as prior
from scripts import archive_epa_frs_institutional as frs
from scripts import azure_source_archive as storage,azure_verified_extension as ext
from scripts.qualify_hrsa_awarded_dictionary import review

KEY="hrsa-awarded-financial-candidates"
FIELDS=("source_ordinal","award_year","amount_cents","reported_state","ccn_evidence")
STATES=("missing_ccn","invalid_ccn","missing_or_unrecognized_state",
        "no_eligible_same_state_ccn","ccn_only_no_text_corroboration",
        "ambiguous_corroboration","unique_corroborated_candidate")
# Keep this source-specific and deliberately narrower than the program-only cohort.
# Exclude individuals, sole proprietorships, ambiguous Other and partnerships.
INSTITUTIONS=prior.ORGANIZATIONAL_CLASSES-{"Partnership","For Profit: General","For Profit: Small Business"}
MAX_CENTS=10**17

def money(value):
    v=value.strip()
    if not v:return None,"blank"
    if not re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,2})?",v):
        return None,"outside_nonnegative_cent_contract"
    whole,_,fraction=v.partition(".")
    n=int(whole)*100+int(fraction.ljust(2,"0"))
    if n>MAX_CENTS:return None,"outside_supported_range"
    return n,"zero" if n==0 else "positive"

def make_code_index(index):
    codes=defaultdict(set)
    for keys in index.values():
        for key in keys:
            dataset,state,ccn=key
            if re.fullmatch(r"[0-9]{6}",ccn):codes[(state,ccn)].add(key)
    return codes

def classify_ccn(row,index,codes,state):
    ccn=row["CCN"].strip()
    if not ccn:return "missing_ccn",None
    if not re.fullmatch(r"[0-9]{6}",ccn):return "invalid_ccn",None
    if not state:return "missing_or_unrecognized_state",None
    by_code=codes.get((state,ccn),set())
    if not by_code:return "no_eligible_same_state_ccn",None
    ident=frs.identity(*(row[k] for k in prior.MATCH))
    by_text=set(index.get(ident,())) if ident is not None else set()
    overlap=by_code & by_text
    if not overlap:return "ccn_only_no_text_corroboration",None
    if len(by_code)!=1 or len(overlap)!=1:
        return "ambiguous_corroboration",None
    return "unique_corroborated_candidate",next(iter(overlap))

def scan(path,expected_headers,index,expected_rows):
    codes=make_code_index(index)
    rows=[];pairs=[];dispositions=Counter();amount_states=Counter()
    ccn_states=Counter();widths=Counter();n=0
    with path.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.reader(f,strict=True)
        head=next(reader)
        named,trailing=prior.header_contract(head)
        require(named==expected_headers and {"Financial Assistance","CCN"}<=set(named),
                "HRSA finance exact header")
        for n,values in enumerate(reader,1):
            require(n<=prior.MAX_ROWS,"HRSA finance row bound")
            require(len(values)==len(named) or (trailing and len(values)==len(head) and values[-1]==""),
                    "HRSA finance row width")
            widths[len(values)]+=1
            row=dict(zip(named,values[:len(named)]))
            if row["Grantee Type Description"].strip() not in INSTITUTIONS:
                dispositions["excluded_noninstitutional_or_unrecognized"]+=1
                continue
            amount,astate=money(row["Financial Assistance"])
            amount_states[astate]+=1
            if amount is None:
                dispositions["excluded_amount_domain"]+=1
                continue
            year=row["Award Year"].strip()
            if not re.fullmatch(r"[0-9]{4}",year) or not 1900<=int(year)<=2100:
                dispositions["excluded_award_year_domain"]+=1
                continue
            st=row["Grantee State Abbreviation"].strip().upper()
            st=st if st in frs.STATES else ""
            cstate,key=classify_ccn(row,index,codes,st)
            ccn_states[cstate]+=1
            rows.append((n,year,amount,st,cstate))
            if key is not None:pairs.append((n,*key))
            dispositions["retained"]+=1
    require(n==expected_rows and n==sum(dispositions.values())==sum(widths.values()),
            "HRSA finance source reconciliation")
    require(len(rows)>0 and sum(ccn_states.values())==len(rows),
            "HRSA finance nonempty and CCN reconciliation")
    require(sum(amount_states.values())==n-dispositions["excluded_noninstitutional_or_unrecognized"],
            "HRSA finance amount domain reconciliation")
    return rows,pairs,{"input_rows":n,"dispositions":dict(dispositions),
                       "institutional_amount_domain":dict(amount_states),
                       "row_width_counts":dict(sorted(widths.items()))}

def summarize(rows,pairs):
    require(rows and len(rows)==len({r[0] for r in rows}) and
            all(type(r[0]) is int and r[0]>0 and re.fullmatch(r"[0-9]{4}",r[1])
                and 1900<=int(r[1])<=2100 and type(r[2]) is int and 0<=r[2]<=MAX_CENTS
                and (not r[3] or r[3] in frs.STATES) and r[4] in STATES for r in rows),
            "HRSA finance restored source domain")
    by_ordinal={r[0]:r for r in rows}
    require(len(pairs)==len({p[0] for p in pairs}) and all(
        p[0] in by_ordinal and p[1] in frs.PACKS and p[2]==by_ordinal[p[0]][3]
        and re.fullmatch(r"[0-9]{6}",p[3]) and by_ordinal[p[0]][4]=="unique_corroborated_candidate"
        for p in pairs),"HRSA finance candidate domain")
    require(len(pairs)==sum(r[4]=="unique_corroborated_candidate" for r in rows),
            "HRSA finance candidate parity")
    return {"stored_rows":len(rows),"derived_financial_observations":len(rows),
            "additional_unique_publisher_observations":0,
            "candidate_pair_rows":len(pairs),"distinct_candidate_provider_keys":len({p[1:] for p in pairs}),
            "ccn_evidence_counts":dict(Counter(r[4] for r in rows)),
            "award_year_counts":dict(Counter(r[1] for r in rows)),
            "zero_amount_rows":sum(r[2]==0 for r in rows),
            "positive_amount_rows":sum(r[2]>0 for r in rows),
            "confirmed_facility_links":0,"confirmed_property_links":0,
            "recipient_identifiers_names_addresses_retained":0,
            "unmatched_raw_ccns_retained":0,"public_promotion":False,
            "amount_unit":"USD cents as publisher row-level awarded grant dollars",
            "scope":"Derived same-edition institutional financial observations, not additional source rows or unique grants. Publisher amounts may be grouped at different accounting grains; no cross-row sums or spending, property, procurement, site or active-status inference."}

def project(rows,pairs,out):
    require(not out.exists(),"HRSA finance projection exists")
    s=summarize(rows,pairs)
    with closing(sqlite3.connect(out)) as db:
        db.execute("CREATE TABLE grant_financial_rows(source_ordinal INTEGER PRIMARY KEY,award_year TEXT NOT NULL,amount_cents INTEGER NOT NULL,reported_state TEXT NOT NULL,ccn_evidence TEXT NOT NULL)")
        db.execute("CREATE TABLE provider_candidates(source_ordinal INTEGER PRIMARY KEY,dataset TEXT NOT NULL,provider_state TEXT NOT NULL,ccn TEXT NOT NULL,FOREIGN KEY(source_ordinal) REFERENCES grant_financial_rows(source_ordinal))")
        db.executemany("INSERT INTO grant_financial_rows VALUES(?,?,?,?,?)",rows)
        db.executemany("INSERT INTO provider_candidates VALUES(?,?,?,?)",pairs)
        db.commit();check_integrity(db)
    return s

def recover(path,summary):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}==
                {"grant_financial_rows","provider_candidates"},"HRSA finance restored schema")
        require(tuple(r[1] for r in db.execute("PRAGMA table_info(grant_financial_rows)"))==FIELDS,
                "HRSA finance restored fields")
        require(tuple(r[1] for r in db.execute("PRAGMA table_info(provider_candidates)"))==
                ("source_ordinal","dataset","provider_state","ccn"),"HRSA finance candidate fields")
        actual=summarize(db.execute("SELECT * FROM grant_financial_rows ORDER BY source_ordinal").fetchall(),
                         db.execute("SELECT * FROM provider_candidates ORDER BY source_ordinal").fetchall())
        require(all(summary[k]==v for k,v in actual.items()),"HRSA finance restored summary parity")

def run(store,national,root):
    proof=json.loads((prior.REPO/"research"/prior.EDITION_PINS["awarded"]).read_text())
    require(proof["status"]=="structural_screen_pass","HRSA finance source qualification")
    url,meta_url,limit=prior.SOURCES["awarded"]
    # Check immutable projection identity before any source download.
    index,pins,coverage=frs.load_directory()
    identity={"cohort":"awarded","csv_sha256":proof["csv_receipt"]["sha256"],
              "dictionary_sha256":proof["dictionary_receipt"]["sha256"],
              "directory_pins":pins,"projector_version":1,"scope":"institutional financial extension"}
    digest=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    rec=storage.existing(store,KEY,digest)
    if rec:
        summary=rec["summary"]
        require(rec["publisher"]["identity"]==identity
                and summary["input_rows"]==proof["profile"]["rows"]
                and summary["additional_unique_publisher_observations"]==0,
                "HRSA finance prior receipt drift")
    else:
        # The program-only archive omitted both amounts and CCN. This is a new
        # projection from exactly the prior qualified edition, not another
        # program-cohort transfer.
        d=root/"metadata.xlsx"; c=root/"source.csv"
        metadata=prior.acquire(meta_url,2_000_000,d,proof["dictionary_receipt"])
        meanings=review(d,proof)
        require(meanings["status"]=="dictionary_definition_extraction_pass"
                and meanings["fields"]["Financial Assistance"]["metadata"]["Data Type"]=="money"
                and meanings["fields"]["CCN"]["metadata"]["Physical Column Name"]=="GRANTEE_CMS_CERT_NUM",
                "HRSA finance dictionary contract")
        raw=prior.acquire(url,limit,c,proof["csv_receipt"])
        rows,pairs,profile=scan(c,[x["header"] for x in proof["profile"]["fields"]],index,proof["profile"]["rows"])
        require(sha(c)==raw["sha256"]==identity["csv_sha256"] and
                sha(d)==metadata["sha256"]==identity["dictionary_sha256"],"HRSA finance source digest drift")
        c.unlink();d.unlink()
        source={"kind":"hrsa_awarded_financial_derived_extension","sha256":digest,
                "identity":identity,"csv":raw,"metadata":metadata,
                "catalog":"https://catalog.data.gov/dataset/grants","retrieved_at":datetime.now(timezone.utc).isoformat()}
        out=root/"projection.sqlite3"
        summary={**project(rows,pairs,out),**profile,"directory_dispositions":coverage}
        audit={"publisher":source,"summary":summary,"projection_sha256":sha(out),
               "projection_bytes":out.stat().st_size,"reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEY,source,out,audit,root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for item in rec["files"]:
        ext.fetch_verified(store,rec["payload_prefix"]+"/"+item["path"],item,restored/item["path"])
    audit=json.loads((restored/"audit.json").read_text())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"]
            and audit["projection_sha256"]==sha(restored/"projection.sqlite3"),
            "HRSA finance recovered receipt")
    recover(restored/"projection.sqlite3",summary)
    ext.unchanged(store,national)
    return {"receipt":rec,"independent_restore":{"status":"PASS","restored_rows":summary["stored_rows"],
            "restored_candidate_pairs":summary["candidate_pair_rows"],"checksum_files":2,
            "sqlite_integrity":"passed","public_promotion":False}}

def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"HRSA finance receipt exists")
    archive.run_key(os.environ);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="hrsa-finance-") as d:result=run(store,national,Path(d))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_HRSA_FINANCIAL_EXTENSION_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        print("FACILITYSIGNAL_HRSA_FINANCIAL_EXTENSION_FAILED",json.dumps(
            {"type":type(e).__name__,"http_status":getattr(e,"code",None),
             "detail":str(e) if isinstance(e,ValueError) and str(e).startswith("HRSA finance ") else None}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()

if __name__=="__main__":main()
