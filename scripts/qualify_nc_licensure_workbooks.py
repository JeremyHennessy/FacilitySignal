"""Bounded NC DHSR hospital/ASC listing structural contract; no retained rows."""
import hashlib, io, json, re, unittest, urllib.request, zipfile
from collections import Counter
from pathlib import PurePosixPath
from openpyxl import load_workbook, Workbook

SOURCES={
    "hospital":"https://info.ncdhhs.gov/dhsr/data/hllist.xlsx?ver=2.7",
    "ambulatory_surgical":"https://info.ncdhhs.gov/dhsr/data/Aslist.xlsx?ver=2.3",
}
MAX_RAW=2*1024*1024
MAX_EXPANDED=16*1024*1024
MAX_SHEETS=10
MAX_ROWS=10000
MAX_COLUMNS=128
# Header categories only. No arbitrary workbook text or cell values in output.
LABELS={
    "facility":{"facility","facility name","hospital","hospital name","name of facility","name"},
    "provider":{"provider","provider name","legal entity","legal identity","owner","ownership"},
    "administrator":{"administrator","administrator name","contact","contact name"},
    "license":{"license","license number","license no","licence number","licence no","license id"},
    "explicit_fid":{"fid","fid number","facility id","facility identifier","facility id number","facility identification number"},
    "ambiguous_id":{"id","identification number","facility number"},
    "site_address":{"site","site address","physical address","facility address","site street"},
    "mailing_address":{"mail","mailing address","mail address"},
    "ambiguous_address":{"address","street address","street"},
    "county":{"county","county name"},
    "city":{"city","town"},
    "state":{"state","st"},
    "zip":{"zip","zip code","zipcode"},
    "phone":{"phone","telephone","phone number"},
    "fax":{"fax","fax number"},
    "email":{"email","e mail","email address"},
    "beds":{"beds","total beds","licensed beds","number of beds"},
    "operating_rooms":{"operating rooms","or rooms","total operating rooms","ors"},
}
def require(condition,message):
    if not condition:raise ValueError(message)

def category(value):
    if not isinstance(value,str) or len(value)>100:return None
    normalized=re.sub(r"[^a-z0-9]+"," ",value.lower()).strip()
    return next((name for name,labels in LABELS.items() if normalized in labels),None)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("NC workbook redirect not approved")

def download(url):
    opener=urllib.request.build_opener(NoRedirect())
    def req(method):
        return opener.open(urllib.request.Request(url,method=method,headers={
            "Accept-Encoding":"identity","User-Agent":"FacilitySignal NC public workbook qualification"}),timeout=40)
    def identity(response):
        require(response.status==200 and response.geturl()==url and response.headers.get("Content-Encoding","identity")=="identity","NC workbook transport")
        v={k:response.headers.get(k) for k in ("ETag","Last-Modified")}
        require(any(v.values()),"NC workbook validators absent")
        return v
    def head():
        with req("HEAD") as response:
            validators=identity(response); size=response.headers.get("Content-Length","")
            require(size.isdigit() and 0<int(size)<=MAX_RAW,"NC workbook declared size")
            return validators,int(size)
    before,size=head()
    with req("GET") as response:
        require(identity(response)==before and response.headers.get("Content-Length") in (None,str(size)),"NC workbook GET edition changed")
        raw=response.read(size+1)
    require(len(raw)==size and head()==(before,size),"NC workbook byte count or edition drift")
    return raw,before

def zip_gate(raw):
    require(0<len(raw)<=MAX_RAW,"NC workbook compressed bound")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries=z.infolist()
        require(0<len(entries)<=256 and len({x.filename for x in entries})==len(entries),"NC workbook member count")
        require(sum(x.file_size for x in entries)<=MAX_EXPANDED,"NC workbook expanded bound")
        for m in entries:
            p=PurePosixPath(m.filename)
            require(not p.is_absolute() and ".." not in p.parts and "\\" not in m.filename and not m.flag_bits&1 and (m.external_attr>>16)&0o170000!=0o120000,"NC workbook unsafe member")
            require(not re.search(r"(?i)(vbaproject|externallinks|embeddings|connections\.xml)",m.filename),"NC workbook active or external content")
        require(z.testzip() is None,"NC workbook CRC")
    return len(entries)

def inspect_sheet(sheet):
    # Do not trust giant Excel dimensions: fail bounded rather than allocate.
    require(sheet.max_row is not None and 0<sheet.max_row<=MAX_ROWS and
            sheet.max_column is not None and 0<sheet.max_column<=MAX_COLUMNS,"NC worksheet dimensions")
    headers=[];nonempty=0;formulas=0;post_header=0
    fid_counts=Counter();fid_seen=set();fid_duplicates=0
    chosen=None
    for i,row in enumerate(sheet.iter_rows(),1):
        values=[c.value for c in row]
        if not any(v is not None and v!="" for v in values):continue
        nonempty+=1
        formulas+=sum(c.data_type=="f" for c in row)
        if i<=20:
            cats=[category(v) for v in values]
            recognized={c for c in cats if c}
            # A label row requires a facility-like label plus several other
            # documented categories; never output unmatched literal cells.
            if "facility" in recognized and len(recognized)>=3:
                candidate={"row_number":i,"recognized_positions":[[j+1,c] for j,c in enumerate(cats) if c],
                           "nonempty_header_cells":sum(v is not None and v!="" for v in values),
                           "header_sha256":hashlib.sha256(json.dumps(values,default=str,ensure_ascii=True,separators=(",",":")).encode()).hexdigest()}
                headers.append(candidate)
                if chosen is None:chosen=(i,cats)
                continue
        if chosen and i>chosen[0]:
            post_header+=1
            # Generic ID / license fields are not treated as FID.
            positions=[j for j,c in enumerate(chosen[1]) if c=="explicit_fid"]
            if len(positions)==1:
                v=values[positions[0]]
                if v is None or v=="":fid_counts["missing"]+=1
                elif isinstance(v,str) and re.fullmatch(r"[0-9]{6}",v):
                    fid_counts["literal_six_digit_text"]+=1
                    if v in fid_seen:fid_duplicates+=1
                    fid_seen.add(v)
                elif type(v) is int:fid_counts["numeric_requires_format_review"]+=1
                else:fid_counts["other_unqualified"]+=1
    return {"declared_rows":sheet.max_row,"declared_columns":sheet.max_column,
            "nonempty_rows":nonempty,"formula_cells":formulas,"recognized_header_candidates":headers,
            "nonempty_rows_after_first_header":post_header,
            "explicit_fid_native_domains":dict(fid_counts),
            "distinct_six_digit_text_literals":len(fid_seen),"repeated_six_digit_text_literals":fid_duplicates,
            "header_ambiguity":len(headers)!=1}

def inspect(raw):
    members=zip_gate(raw)
    book=load_workbook(io.BytesIO(raw),read_only=True,data_only=False,keep_links=False)
    try:
        require(0<len(book.worksheets)<=MAX_SHEETS,"NC workbook sheet bound")
        summaries=[inspect_sheet(s) for s in book.worksheets]
    finally:book.close()
    return {"compressed_bytes":len(raw),"source_sha256":hashlib.sha256(raw).hexdigest(),
            "zip_members":members,"worksheets":summaries,"retained_rows":0,
            "private_inputs":0,"azure_writes":0,"public_promotion":False}

def qualify():
    results={}
    for key,url in SOURCES.items():
        raw,validators=download(url)
        results[key]={"url":url,"validators":validators,**inspect(raw)}
    return {"status":"STRUCTURAL_PASS","sources":results,
            "scope":"Public workbook structural inspection only; header labels classified, no administrator/contact values or row records retained, no state FID, provider, physical site or project linkage asserted."}

class Fixture(unittest.TestCase):
    def fixture(self,rows):
        b=Workbook();s=b.active
        for row in rows:s.append(row)
        stream=io.BytesIO();b.save(stream);b.close();return stream.getvalue()
    def test_explicit_fid_only(self):
        out=inspect(self.fixture([["Hospital listing"],["Facility","FID","County","Administrator","ID"],
                                   ["Example","001234","Example county","DO NOT EMIT","L01"],
                                   ["Other","001234","Example county","DO NOT EMIT","L02"],
                                   ["Third",1234,"Example county","DO NOT EMIT","L03"]]))
        s=out["worksheets"][0]
        self.assertEqual(s["explicit_fid_native_domains"],{"literal_six_digit_text":2,"numeric_requires_format_review":1})
        self.assertEqual(s["distinct_six_digit_text_literals"],1)
        self.assertEqual(s["repeated_six_digit_text_literals"],1)
        self.assertNotIn("001234",json.dumps(out));self.assertNotIn("DO NOT EMIT",json.dumps(out))
    def test_license_is_not_fid(self):
        s=inspect(self.fixture([["Facility","License Number","County"],["Example","001234","Example county"]]))["worksheets"][0]
        self.assertEqual(s["explicit_fid_native_domains"],{})
    def test_unsafe_zip(self):
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,"w") as z:z.writestr("../evil","x")
        with self.assertRaises(ValueError):zip_gate(stream.getvalue())
if __name__=="__main__":
    try:print("FACILITYSIGNAL_NC_LICENSURE_WORKBOOK_CONTRACT",json.dumps(qualify(),sort_keys=True))
    except Exception as e:
        print("FACILITYSIGNAL_NC_LICENSURE_WORKBOOK_FAILED",type(e).__name__,getattr(e,"code",None),str(e) if isinstance(e,ValueError) and str(e).startswith("NC workbook") else "")
        raise SystemExit(1) from None
