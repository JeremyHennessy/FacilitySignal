"""NC DHSR current-year CON decisions: exact source observations, not projects in operation."""
import argparse,hashlib,json,os,re,sqlite3,tempfile
from collections import Counter
from contextlib import closing
from datetime import datetime,timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request,build_opener,HTTPRedirectHandler

import azure_national_archive as archive
from build_combined import require,sha,readonly,check_integrity
from scripts import azure_source_archive as storage,azure_verified_extension as ext

URL="https://info.ncdhhs.gov/dhsr/coneed/decisions/index.html"
DOC="https://info.ncdhhs.gov/dhsr/coneed/overview.html"
KEY="nc-con-2026-decisions"
HEADER=("county","project id","facility","fid","facility type","project description","application review date","decision date","decision","findings")
MONTHS=set(range(1,11))
MAX_BYTES=4_000_000
MAX_ROWS=3000
COLS=("source_ordinal","decision_month","project_id","fid","fid_state","county","reported_facility_type","application_review_date","decision_date","reported_decision")
TOPICS={
    "dialysis_station_mention":r"\bdialysis stations?\b",
    "mri_mention":r"\bMRI\b|magnetic resonance imaging",
    "pet_mention":r"\bPET\b|positron emission tomography",
    "ct_mention":r"\bCT (?:scanner|simulator|scan)\b",
    "linear_accelerator_mention":r"\blinear accelerators?\b",
    "operating_room_mention":r"\boperating rooms?\b|\bORs?\b",
    "catheterization_mention":r"\bcardiac catheteri[sz]ation\b",
    "emergency_department_mention":r"\bemergency departments?\b",
    "bed_mention":r"\bbeds?\b",
    "construction_mention":r"\bconstruct(?:ion|ed|ing)?\b",
    "relocation_mention":r"\brelocat(?:e|ed|ing|ion)\b",
    "cost_overrun_mention":r"\bcost overruns?\b",
}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):return None

def get():
    req=Request(URL,headers={"User-Agent":"FacilitySignal source qualification","Accept":"text/html","Accept-Encoding":"identity"})
    with build_opener(NoRedirect()).open(req,timeout=60) as res:
        require(res.status==200 and res.geturl()==URL and res.headers.get_content_type()=="text/html",
                "NC CON publisher transport")
        raw=res.read(MAX_BYTES+1)
        require(0<len(raw)<=MAX_BYTES,"NC CON response bound")
        length=res.headers.get("Content-Length")
        require(length is None or int(length)==len(raw),"NC CON response completeness")
        encoding=res.headers.get_content_charset() or "utf-8"
        require(encoding.lower() in {"utf-8","utf8","windows-1252","iso-8859-1","us-ascii"},"NC CON encoding domain")
        return raw,encoding

class Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth=0;self.table=None;self.row=None;self.cell=None;self.tables=[]
    def handle_starttag(self,tag,attrs):
        if tag=="table":
            self.depth+=1
            if self.depth==1:self.table=[]
            else:
                if self.cell is not None:self.cell["complex"]=True
        if self.depth!=1:return
        if tag=="tr":
            require(self.row is None and self.cell is None,"NC CON malformed table row")
            self.row=[]
        elif tag in {"td","th"} and self.row is not None:
            require(self.cell is None,"NC CON malformed table cell")
            attrs=dict(attrs)
            self.cell={"text":[],"complex":any(attrs.get(k,"1")!="1" for k in ("rowspan","colspan"))}
        elif tag in {"br","p","div"} and self.cell is not None:self.cell["text"].append(" ")
    def handle_data(self,data):
        if self.depth==1 and self.cell is not None:self.cell["text"].append(data)
    def handle_endtag(self,tag):
        if tag=="table":
            if self.depth==1:
                require(self.row is None and self.cell is None,"NC CON unfinished row")
                self.tables.append(self.table);self.table=None
            self.depth-=1
            return
        if self.depth!=1:return
        if tag in {"td","th"} and self.cell is not None:
            self.row.append((" ".join("".join(self.cell["text"]).split()),self.cell["complex"]))
            self.cell=None
        elif tag=="tr" and self.row is not None:
            require(self.cell is None,"NC CON unfinished cell")
            self.table.append(self.row);self.row=None

def day(value):
    require(re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}",value) is not None,"NC CON date syntax")
    try:return datetime.strptime(value,"%m/%d/%Y").date()
    except ValueError:raise ValueError("NC CON invalid date") from None

def parse(text):
    parser=Tables();parser.feed(text);parser.close()
    require(parser.depth==0,"NC CON unfinished table")
    rows=[];topics=[];months=set();counts=Counter()
    for table in parser.tables:
        matches=[i for i,r in enumerate(table) if tuple(v.lower() for v,_ in r)==HEADER]
        if not matches:continue
        require(len(matches)==1,"NC CON repeated header")
        i=matches[0];require(all(not complex_ for _,complex_ in table[i]),"NC CON header span")
        current=[]
        for row in table[i+1:]:
            if not any(v for v,_ in row):continue
            require(len(row)==len(HEADER) and all(not complex_ for _,complex_ in row),"NC CON decision table width")
            county,project,name,fid,typ,description,review,decision,outcome,findings=[v for v,_ in row]
            require(re.fullmatch(r"[A-Za-z]-\d{4,7}-\d{2}",project) is not None,"NC CON project key")
            require(re.fullmatch(r"[A-Za-z][A-Za-z .,'&/-]{0,79}",county) is not None,"NC CON county literal")
            require(re.fullmatch(r"[A-Za-z][A-Za-z0-9 /&().-]{0,79}",typ) is not None,"NC CON facility type literal")
            require(bool(name) and bool(description) and len(description)<=15000,"NC CON source description")
            r,d=day(review),day(decision)
            require(r<=d and d.year==2026 and d.month in MONTHS,"NC CON decision period")
            require(outcome in {"Conditional Approval","Denied","Approved","Approval"} and findings=="Findings","NC CON decision domain")
            fs="single_six_digit_fid" if re.fullmatch(r"\d{6}",fid) else "missing" if not fid else "unresolved_fid_literal"
            ordinal=len(rows)+1
            rows.append((ordinal,d.strftime("%Y-%m"),project,fid if fs=="single_six_digit_fid" else None,fs,county,typ,r.isoformat(),d.isoformat(),outcome))
            topics.extend((ordinal,k) for k,p in TOPICS.items() if re.search(p,description,re.I))
            current.append(d.month)
            require(len(rows)<=MAX_ROWS,"NC CON row bound")
        require(current and len(set(current))==1 and current[0] not in months,"NC CON monthly table grain")
        months.add(current[0]);counts[current[0]]=len(current)
    require(months==MONTHS and sum(counts.values())==len(rows)>0,"NC CON month coverage")
    return rows,topics

def summarize(rows,topics):
    require(rows and len(rows)<=MAX_ROWS and [r[0] for r in rows]==list(range(1,len(rows)+1)),"NC CON source ordinal coverage")
    require({int(r[1][-2:]) for r in rows}==MONTHS,"NC CON projected month coverage")
    for ordinal,month,project,fid,fs,county,typ,review,decision,outcome in rows:
        require(re.fullmatch(r"[A-Za-z]-\d{4,7}-\d{2}",project) is not None and
                decision.startswith(month+"-") and month.startswith("2026-") and review<=decision,
                "NC CON retained key/date")
        require(fs in {"single_six_digit_fid","missing","unresolved_fid_literal"} and
                ((fs=="single_six_digit_fid" and isinstance(fid,str) and re.fullmatch(r"\d{6}",fid)) or
                (fs!="single_six_digit_fid" and fid is None)),"NC CON retained FID domain")
        require(outcome in {"Conditional Approval","Denied","Approved","Approval"},"NC CON retained decision")
    require(len(topics)==len(set(topics)) and all(type(i) is int and 1<=i<=len(rows) and t in TOPICS for i,t in topics),
            "NC CON topic evidence domain")
    projects=Counter(r[2].upper() for r in rows)
    return {"stored_rows":len(rows),"decision_rows_by_month":dict(Counter(r[1] for r in rows)),
            "reported_decisions":dict(Counter(r[9] for r in rows)),
            "reported_facility_type_counts":dict(Counter(r[6] for r in rows)),
            "fid_value_states":dict(Counter(r[4] for r in rows)),
            "distinct_casefolded_project_ids":len(projects),
            "repeated_project_id_rows":len(rows)-len(projects),
            "distinct_single_fid_literals":len({r[3] for r in rows if r[3] is not None}),
            "description_mention_counts":dict(Counter(t for _,t in topics)),
            "description_mention_rows":len(topics),"confirmed_installed_units":0,
            "confirmed_current_projects":0,"confirmed_facility_links":0,
            "raw_facility_names_descriptions_contacts_addresses_retained":0,"public_promotion":False,
            "scope":"NC 2026 January–October published CON decision table observations. Project IDs and state FID literals are separate source identifiers, not CMS CCNs. Topic flags are explicit description mentions, not quantities, approvals, installation, operational status or purchasing intent. No facility identity attribution, no findings PDFs acquired; application logs, appeals, issued certificates and later development are separate sources."}

def project(rows,topics,path):
    s=summarize(rows,topics)
    require(not path.exists(),"NC CON projection exists")
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE decisions(source_ordinal INTEGER PRIMARY KEY,"+",".join(k+" TEXT" for k in COLS[1:])+")")
        db.execute("CREATE TABLE description_mentions(source_ordinal INTEGER,topic TEXT,PRIMARY KEY(source_ordinal,topic))")
        db.executemany("INSERT INTO decisions VALUES("+",".join("?" for _ in COLS)+")",rows)
        db.executemany("INSERT INTO description_mentions VALUES(?,?)",topics)
        db.commit();check_integrity(db)
    return s

def recover(path,summary):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"decisions","description_mentions"},"NC CON recovery tables")
        require(tuple(r[1] for r in db.execute("PRAGMA table_info(decisions)"))==COLS,"NC CON recovery columns")
        rows=db.execute("SELECT * FROM decisions ORDER BY source_ordinal").fetchall()
        topics=db.execute("SELECT * FROM description_mentions ORDER BY 1,2").fetchall()
        require(summarize(rows,topics)==summary,"NC CON recovery summary")
    return len(rows),len(topics)

def run(store,national,root):
    raw,encoding=get();rows,topics=parse(raw.decode(encoding,errors="strict"))
    # Small public HTML page, independently request a second exact snapshot
    # to reject in-flight revisions; no other URLs or findings PDFs.
    other,other_encoding=get()
    require(raw==other and encoding==other_encoding,"NC CON publisher edition changed")
    source={"url":URL,"documentation":DOC,"kind":"nc_con_decisions_2026_jan_oct_projection",
            "sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"encoding":encoding,
            "decision_months":["2026-"+str(i).zfill(2) for i in sorted(MONTHS)],
            "retrieved_at":datetime.now(timezone.utc).isoformat()}
    out=root/"projection.sqlite3";s=project(rows,topics,out)
    rec=storage.existing(store,KEY,source["sha256"])
    if rec:require(rec["summary"]==s and rec["publisher"]["url"]==URL,"NC CON existing receipt mismatch")
    else:
        audit={"publisher":source,"summary":s,"projection_sha256":sha(out),"projection_bytes":out.stat().st_size,
               "reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEY,source,out,audit,root,national)
    recovered=root/"restored";recovered.mkdir(mode=0o700)
    for item in rec["files"]:
        ext.fetch_verified(store,rec["payload_prefix"]+"/"+item["path"],item,recovered/item["path"])
    audit=json.loads((recovered/"audit.json").read_text())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==s and audit["projection_sha256"]==sha(recovered/"projection.sqlite3"),"NC CON restored receipt")
    n,m=recover(recovered/"projection.sqlite3",s);ext.unchanged(store,national)
    return {"receipt":rec,"independent_restore":{"status":"PASS","restored_decision_rows":n,
            "restored_description_mentions":m,"checksum_files":2,"sqlite_integrity":"passed","public_promotion":False}}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    require(not args.receipt.exists(),"NC CON receipt exists")
    archive.run_key(os.environ);os.umask(0o077);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="nc-con-decisions-") as tmp:result=run(store,national,Path(tmp))
        with args.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_NC_CON_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as exc:
        print("FACILITYSIGNAL_NC_CON_FAILED",json.dumps({"type":type(exc).__name__,"http_status":getattr(exc,"code",None),
              "detail":str(exc) if isinstance(exc,ValueError) and str(exc).startswith("NC CON ") else None}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()
if __name__=="__main__":main()
