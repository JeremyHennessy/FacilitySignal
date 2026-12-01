"""NC DHSR 2026 no-review/exemption response observations; no personal or raw description retention."""
import argparse,hashlib,json,os,re,sqlite3,tempfile
from collections import Counter
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path
from urllib.request import Request,build_opener,HTTPRedirectHandler
import azure_national_archive as archive
from build_combined import require,sha,readonly,check_integrity
from scripts import azure_source_archive as storage,azure_verified_extension as ext
from scripts.archive_nc_con_decisions import Tables,day

URL="https://info.ncdhhs.gov/dhsr/coneed/reviews/index.html"
KEY="nc-con-2026-no-review-exemptions"
HEADER=("record num","county","facility","fid","business","date received","type of request","approved?","date of response","project description","review analyst")
MONTHS=set(range(1,11))
MAX_BYTES=4_000_000
MAX_ROWS=3000
COLS=("source_ordinal","response_month","record_num","fid","fid_state","county_state","received_date","response_date","reported_request","reported_approved")
TOPICS={
 "mri":r"\bMRI\b|magnetic resonance imaging",
 "ct":r"\bCT\s*(?:scanner|simulator|scan)\b|\bSPECT/CT\b",
 "pet":r"\bPET\b|positron emission tomography",
 "linear_accelerator":r"\blinear accelerators?\b",
 "surgical_robot":r"\bsurgical robots?\b|\bda Vinci\b",
 "cardiac_catheterization":r"\bcardiac catheteri[sz]ation\b",
 "interventional_radiology":r"\binterventional radiology\b",
 "operating_room":r"\boperating rooms?\b",
 "emergency_department":r"\bemergency departments?\b",
 "dialysis":r"\bdialysis stations?\b",
 "mechanical":r"\bmechanical improvements?\b|\bHVAC\b",
 "replacement":r"\breplac(?:e|ed|ement|ing)\b",
 "ownership":r"\bownership\b|\bmembership interests?\b",
 "licensee_operator":r"\blicensee\b|\boperator\b|\blicensure\b",
 "property_acquisition":r"\bacquisition of real property\b|\bpurchase of (?:an? |the )?existing facility\b",
 "construction":r"\bconstruct(?:ion|ed|ing)?\b",
 "relocation":r"\brelocat(?:e|ed|ing|ion)\b",
 "bed":r"\bbeds?\b",
}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*a,**kw): return None

def get():
    req=Request(URL,headers={"User-Agent":"FacilitySignal source qualification","Accept":"text/html","Accept-Encoding":"identity"})
    with build_opener(NoRedirect()).open(req,timeout=60) as res:
        require(res.status==200 and res.geturl()==URL and res.headers.get_content_type()=="text/html","NC exemption transport")
        raw=res.read(MAX_BYTES+1)
        require(0<len(raw)<=MAX_BYTES,"NC exemption response bound")
        length=res.headers.get("Content-Length")
        require(length is None or int(length)==len(raw),"NC exemption response completeness")
        encoding=res.headers.get_content_charset() or "utf-8"
        require(encoding.lower() in {"utf-8","utf8","windows-1252","iso-8859-1","us-ascii"},"NC exemption encoding")
    return raw,encoding

def qualified_tables(text, known_edition=False):
    """Only the observed malformed edition may use HTML5 reconstruction."""
    parser=Tables();parser.feed(text);parser.close()
    if parser.depth==0:
        return parser.tables
    require(known_edition,"NC exemption unfinished table")
    import html5lib
    doc=html5lib.HTMLParser(namespaceHTMLElements=False).parse(text)
    tables=[]
    for table in doc.iter("table"):
        rows=[r for section in list(table) for r in ([section] if section.tag=="tr" else list(section) if section.tag in {"thead","tbody","tfoot"} else []) if r.tag=="tr"]
        cells=[[c for c in list(r) if c.tag in {"td","th"}] for r in rows]
        def value(c):
            return " ".join("".join(c.itertext()).split())
        indices=[i for i,cs in enumerate(cells) if tuple(value(c).lower() for c in cs)==HEADER]
        if not indices:continue
        require(len(indices)==1,"NC exemption repeated header")
        out=[]
        for i,cs in enumerate(cells[indices[0]:]):
            row=[]
            for c in cs:
                v=value(c); span=c.get("colspan","1")
                require(c.get("rowspan","1")=="1" and not list(c.iter("table")),"NC exemption complex row")
                if span=="1":row.append((v,False))
                else:
                    # Only blank County/Facility/FID groups may occupy three columns.
                    require(i>0 and span=="3" and len(row)==1 and not v,"NC exemption unqualified colspan")
                    row.extend([("",False)]*3)
            out.append(row)
        tables.append(out)
    return tables

def parse(text,months=MONTHS,known_edition=False):
    rows=[];topics=[];seen=set()
    for table in qualified_tables(text,known_edition):
        matches=[i for i,r in enumerate(table) if tuple(v.lower() for v,_ in r)==HEADER]
        if not matches:continue
        require(len(matches)==1,"NC exemption repeated header")
        i=matches[0];require(all(not c for _,c in table[i]),"NC exemption header span")
        current=[]
        for row in table[i+1:]:
            if not any(v for v,_ in row):continue
            require(len(row)==len(HEADER) and all(not c for _,c in row),"NC exemption row width")
            record,county,_facility,fid,_business,received,request,approved,response,description,_analyst=[v for v,_ in row]
            require(re.fullmatch(r"[0-9]{1,9}",record) is not None,"NC exemption record literal")
            r,d=day(received),day(response)
            require(d.year==2026 and d.month in months,"NC exemption date period")
            require(request.casefold() in {"exemption","no review"} and approved.casefold() in {"yes","no",""},"NC exemption response domain")
            require(bool(description) and len(description)<=15000,"NC exemption description bound")
            fs="single_six_digit_fid" if re.fullmatch(r"[0-9]{6}",fid) else "missing" if not fid else "unresolved_fid_literal"
            ordinal=len(rows)+1
            rows.append((ordinal,d.strftime("%Y-%m"),record,fid if fs=="single_six_digit_fid" else None,fs,"reported" if county else "missing",r.isoformat(),d.isoformat(),request,approved))
            topics.extend((ordinal,k) for k,pattern in TOPICS.items() if re.search(pattern,description,re.I))
            current.append(d.month)
            require(len(rows)<=MAX_ROWS,"NC exemption row bound")
        require(current and len(set(current))==1 and current[0] not in seen,"NC exemption month grain")
        seen.add(current[0])
    require(seen==months and rows,"NC exemption month coverage")
    return rows,topics

def summarize(rows,topics,months=MONTHS):
    require(rows and len(rows)<=MAX_ROWS and [r[0] for r in rows]==list(range(1,len(rows)+1)),"NC exemption ordinal coverage")
    require({int(r[1][-2:]) for r in rows}==months,"NC exemption projected month coverage")
    for ordinal,month,record,fid,fs,county,received,response,request,approved in rows:
        require(re.fullmatch(r"[0-9]{1,9}",record) and response.startswith(month+"-") and month.startswith("2026-"),"NC exemption retained key/date")
        require(fs in {"single_six_digit_fid","missing","unresolved_fid_literal"} and ((fs=="single_six_digit_fid" and isinstance(fid,str) and re.fullmatch(r"[0-9]{6}",fid)) or (fs!="single_six_digit_fid" and fid is None)),"NC exemption retained FID")
        require(county in {"reported","missing"} and request.casefold() in {"exemption","no review"} and approved.casefold() in {"yes","no",""},"NC exemption retained response")
    require(len(topics)==len(set(topics)) and all(type(i) is int and 1<=i<=len(rows) and t in TOPICS for i,t in topics),"NC exemption topic domain")
    return {"stored_rows":len(rows),"response_rows_by_month":dict(Counter(r[1] for r in rows)),
      "received_after_response_rows":sum(r[6]>r[7] for r in rows),
      "reported_requests":dict(Counter(r[8] for r in rows)),"reported_approved":dict(Counter(r[9] for r in rows)),
      "approval_missing_rows":sum(not r[9] for r in rows),
      "fid_value_states":dict(Counter(r[4] for r in rows)),"county_value_states":dict(Counter(r[5] for r in rows)),
      "distinct_record_num_literals":len({r[2] for r in rows}),"repeated_record_num_rows":len(rows)-len({r[2] for r in rows}),
      "distinct_single_fid_literals":len({r[3] for r in rows if r[3] is not None}),
      "description_mention_counts":dict(Counter(t for _,t in topics)),"description_mention_rows":len(topics),
      "confirmed_installed_units":0,"confirmed_property_links":0,"confirmed_current_project_status":0,
      "raw_names_descriptions_contacts_addresses_asset_serials_retained":0,"public_promotion":False,
      "scope":"Published 2026 January–October NC no-review/exemption response observations. Record numbers may repeat and are not unique projects; FIDs are state literals, not CMS CCNs. Topic flags are description mentions, not installation, ownership transfer, purchasing intent or current project status. No individual records, raw names, descriptions, analyst names, addresses or serials retained."}

def project(rows,topics,path):
    result=summarize(rows,topics)
    require(not path.exists(),"NC exemption projection exists")
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE responses(source_ordinal INTEGER PRIMARY KEY,"+",".join(k+" TEXT" for k in COLS[1:])+")")
        db.execute("CREATE TABLE description_mentions(source_ordinal INTEGER,topic TEXT,PRIMARY KEY(source_ordinal,topic))")
        db.executemany("INSERT INTO responses VALUES("+",".join("?" for _ in COLS)+")",rows)
        db.executemany("INSERT INTO description_mentions VALUES(?,?)",topics)
        db.commit();check_integrity(db)
    return result

def recover(path,summary):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"responses","description_mentions"},"NC exemption restored schema")
        require(tuple(r[1] for r in db.execute("PRAGMA table_info(responses)"))==COLS,"NC exemption restored columns")
        rows=db.execute("SELECT * FROM responses ORDER BY source_ordinal").fetchall()
        topics=db.execute("SELECT * FROM description_mentions ORDER BY 1,2").fetchall()
        require(summarize(rows,topics)==summary,"NC exemption restored summary")
    return len(rows),len(topics)

def diagnose_markup(text):
    # Read-only diagnostic: no raw cell values, identifiers or repaired rows emitted.
    from html.parser import HTMLParser
    import html5lib
    class Tags(HTMLParser):
        def __init__(self):
            super().__init__();self.stack=[];self.opens=0;self.closes=0;self.unmatched_closes=0
        def handle_starttag(self,tag,attrs):
            if tag=="table":self.opens+=1;self.stack.append(self.getpos()[0])
        def handle_endtag(self,tag):
            if tag=="table":
                self.closes+=1
                if self.stack:self.stack.pop()
                else:self.unmatched_closes+=1
    tags=Tags();tags.feed(text);tags.close()
    parser=html5lib.HTMLParser(namespaceHTMLElements=False)
    doc=parser.parse(text)
    matches=[]
    for table in doc.iter("table"):
        rows=[r for section in list(table) for r in ([section] if section.tag=="tr" else list(section) if section.tag in {"thead","tbody","tfoot"} else []) if r.tag=="tr"]
        cells=[[c for c in list(r) if c.tag in {"th","td"}] for r in rows]
        normalized=lambda c:" ".join("".join(c.itertext()).split()).lower()
        indices=[i for i,cs in enumerate(cells) if tuple(normalized(c) for c in cs)==HEADER]
        if not indices:continue
        after=cells[indices[0]+1:]
        matches.append({"header_matches":len(indices),"row_widths":dict(Counter(len(cs) for cs in after)),"nonempty_rows":sum(any(normalized(c) for c in cs) for cs in after),"span_cells":sum(any(c.get(k,"1")!="1" for k in ("rowspan","colspan")) for cs in after for c in cs)})
    return {"table_open_tags":tags.opens,"table_close_tags":tags.closes,"unmatched_open_line_numbers":tags.stack,"unmatched_close_tags":tags.unmatched_closes,"html5_error_codes":dict(Counter(e[1] for e in parser.errors)),"html5_matching_tables":len(matches),"html5_table_profiles":matches,"retained_rows":0}

def acquire():
    raw,encoding=get(); decoded=raw.decode(encoding,errors="strict")
    try: rows,topics=parse(decoded,known_edition=hashlib.sha256(raw).hexdigest()=="fb15ee0ca79ee40ad3d0d884707555ef9fb7cf06bf42e125d5fd7a0346635a4b")
    except ValueError:
        print("FACILITYSIGNAL_NC_EXEMPTION_MARKUP_DIAGNOSTIC",json.dumps({"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),**diagnose_markup(decoded)},sort_keys=True),flush=True)
        raise
    other,other_encoding=get()
    require(raw==other and encoding==other_encoding,"NC exemption publisher edition drift")
    source={"url":URL,"documentation":URL,"kind":"nc_con_no_review_exemptions_2026_jan_oct_projection",
        "sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"encoding":encoding,
        "response_months":["2026-"+str(i).zfill(2) for i in sorted(MONTHS)],"retrieved_at":datetime.now(timezone.utc).isoformat()}
    return source,rows,topics

def run(store,national,root):
    source,rows,topics=acquire()
    out=root/"projection.sqlite3";summary=project(rows,topics,out)
    rec=storage.existing(store,KEY,source["sha256"])
    if rec:require(rec["summary"]==summary and rec["publisher"]["url"]==URL,"NC exemption existing receipt mismatch")
    else:rec=storage.publish(store,KEY,source,out,{"publisher":source,"summary":summary,"projection_sha256":sha(out),"projection_bytes":out.stat().st_size,"reuse_review":"pending","public_promotion":False},root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for f in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+f["path"],f,restored/f["path"])
    audit=json.loads((restored/"audit.json").read_text());db=restored/"projection.sqlite3"
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==summary and audit["projection_sha256"]==sha(db),"NC exemption restored receipt")
    n,m=recover(db,summary);ext.unchanged(store,national)
    return {"receipt":rec,"independent_restore":{"status":"PASS","restored_response_rows":n,"restored_description_mentions":m,"checksum_files":2,"sqlite_integrity":"passed","public_promotion":False}}

def main():
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument("--qualify",action="store_true");g.add_argument("--receipt",type=Path);a=p.parse_args()
    if a.qualify:
        source,rows,topics=acquire()
        print("FACILITYSIGNAL_NC_EXEMPTION_QUALIFICATION",json.dumps({"source":source,"summary":summarize(rows,topics),"retained_rows":0,"azure_writes":0},sort_keys=True))
        return
    require(not a.receipt.exists(),"NC exemption receipt exists");archive.run_key(os.environ);os.umask(0o077)
    store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="nc-con-exemptions-") as d:result=run(store,national,Path(d))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_NC_EXEMPTION_VERIFIED",json.dumps(result,sort_keys=True))
    finally:store.close()

if __name__=="__main__":main()
