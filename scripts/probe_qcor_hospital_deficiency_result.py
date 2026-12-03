"""One public, read-only FS-022 report query; no row values or hidden controls emitted."""
import argparse
import hashlib
import json
import re
from collections import Counter
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPCookieProcessor
from scripts.qualify_qcor_hospital_deficiency_contract import URL, MAX_BYTES, NoRedirect, require, qualify, endpoint

YEAR = "2025"
MAX_RESULT = 4 * 1024 * 1024


class Submission(HTMLParser):
    """Keep browser form defaults in memory only. Never serialize controls to audit."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.forms = []; self.form = None; self.select = None; self.option = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            require(self.form is None, "nested form")
            self.form = {"method": (a.get("method") or "get").lower(),
                         "action": a.get("action"), "inputs": [], "selects": []}
        if self.form is None: return
        if tag == "select":
            require(self.select is None, "nested select")
            self.select = {"name":a.get("name"),"multiple":"multiple" in a,
                           "disabled":"disabled" in a,"options":[]}
            self.form["selects"].append(self.select)
        elif tag == "option" and self.select is not None:
            self.finish_option()
            self.option = {"value":a.get("value"),"selected":"selected" in a,
                           "disabled":"disabled" in a,"parts":[]}
        elif tag == "input":
            self.form["inputs"].append((a.get("name"),(a.get("type") or "text").lower(),
                                        a.get("value"),"checked" in a,"disabled" in a))
    def handle_data(self, data):
        if self.option is not None: self.option["parts"].append(data)
    def finish_option(self):
        if self.option is not None:
            o=self.option; o["label"]=" ".join("".join(o.pop("parts")).split())
            if o["value"] is None: o["value"]=o["label"]
            self.select["options"].append(o); self.option=None
    def handle_endtag(self,tag):
        if tag == "option": self.finish_option()
        elif tag == "select" and self.select is not None:
            self.finish_option(); self.select=None
        elif tag == "form" and self.form is not None:
            require(self.select is None, "unclosed select")
            self.forms.append(self.form);self.form=None


def form_body(raw):
    contract=qualify(raw)
    require(contract["method"]=="post" and contract["same_origin_action_path"]=="/Deficiency_Count_Hospitals",
            "exact report action")
    p=Submission();p.feed(raw.decode("utf-8",errors="strict"));p.close()
    require(p.form is None,"unclosed form")
    candidates=[f for f in p.forms if {"year_type","begin_year","end_year"} <= {s["name"] for s in f["selects"]}]
    require(len(candidates)==1,"one year form")
    f=candidates[0];require(f["method"]=="post" and endpoint(f["action"])=="/Deficiency_Count_Hospitals","same report")
    pairs=[];seen=Counter()
    for name,kind,value,checked,disabled in f["inputs"]:
        if not name or disabled:continue
        if name=="uncorrected":
            require(kind=="checkbox","correction filter type")
            pairs.append((name,value if value is not None else "on"));seen[name]+=1
        elif kind=="hidden" or kind=="text":pairs.append((name,value or ""))
        elif kind in {"checkbox","radio"} and checked:pairs.append((name,value if value is not None else "on"))
        elif kind in {"submit","button","reset","checkbox","radio"}:continue
        else:raise ValueError("unsupported named input")
    for s in f["selects"]:
        name=s["name"]
        if not name or s["disabled"]:continue
        options=[o for o in s["options"] if not o["disabled"]]
        if name in {"year_type","begin_year","end_year"}:
            labels={"calendar","calendar year"} if name=="year_type" else {YEAR}
            chosen=[o for o in options if o["label"].casefold() in labels]
            require(not s["multiple"] and len(chosen)==1,"explicit year choice not available")
            seen[name]+=1
        else:
            chosen=[o for o in options if o["selected"]]
            if not s["multiple"]:
                require(len(chosen)<=1,"ambiguous single default")
                chosen=chosen or options[:1]
        for o in chosen:pairs.append((name,o["value"]))
    require(seen==Counter({"uncorrected":1,"year_type":1,"begin_year":1,"end_year":1}),"required report controls")
    require(len(pairs)<=500 and all(len(k)<=100 and len(v)<=4096 for k,v in pairs),"request bound")
    body=urlencode(pairs).encode("ascii");require(0<len(body)<=65536,"request bytes bound")
    return body


class Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.stack=[];self.tables=[]
    def handle_starttag(self,tag,attrs):
        if tag=="table":self.stack.append({"rows":[],"row":None,"cell":None})
        elif self.stack:
            t=self.stack[-1]
            if tag=="tr":t["row"]=[]
            elif tag in {"th","td"} and t["row"] is not None:t["cell"]=[tag,[]]
    def handle_data(self,data):
        if self.stack and self.stack[-1]["cell"] is not None:self.stack[-1]["cell"][1].append(data)
    def handle_endtag(self,tag):
        if not self.stack:return
        t=self.stack[-1]
        if tag in {"th","td"} and t["cell"] is not None and t["row"] is not None:
            kind,parts=t["cell"];t["row"].append((kind," ".join("".join(parts).split())));t["cell"]=None
        elif tag=="tr" and t["row"] is not None:
            if t["row"]:t["rows"].append(t["row"])
            t["row"]=None
        elif tag=="table":self.tables.append(self.stack.pop())


def table_shape_metadata(raw):
    """Bounded aggregate diagnostics only; do not emit cell text or retained records."""
    require(0<len(raw)<=MAX_RESULT,"result byte bound")
    parser=Tables();parser.feed(raw.decode("utf-8",errors="strict"));parser.close()
    return {"closed_tables":len(parser.tables),"unclosed_table_depth":len(parser.stack),
            "closed_table_row_counts":[len(x["rows"]) for x in parser.tables[:100]],
            "open_table_row_counts":[len(x["rows"]) for x in parser.stack[:20]],
            "open_table_pending_row_count":sum(x["row"] is not None for x in parser.stack),
            "open_table_pending_cell_count":sum(x["cell"] is not None for x in parser.stack)}


HEADER_VOCABULARY={"state","cms region","region","provider","provider name","hospital","hospital name","ccn",
    "provider number","provider type","deficiency tag","tag","tag number","deficiency count","count",
    "number of deficiencies","total deficiencies","uncorrected deficiencies","deficiencies","total",
    "survey type","survey focus","description","tag description","regulation","fiscal year","calendar year","year",
    "total providers","number of providers","number of surveys","surveys","level of deficiency",
    "deficiency description","state name","total hospitals","hospital type","number of hospitals","region name"}

def closed_table_header_diagnostic(raw,normalized):
    """Only fixed-vocabulary header matches and structural counts, no report values."""
    require(0<len(raw)<=MAX_RESULT and 0<len(normalized)<=MAX_RESULT,"result byte bound")
    a=Tables();a.feed(raw.decode("utf-8",errors="strict"));a.close()
    b=Tables();b.feed(normalized.decode("utf-8",errors="strict"));b.close()
    require(len(a.tables)<=100 and len(b.tables)<=100,"diagnostic table bound")
    def sig(t):return hashlib.sha256(json.dumps(t["rows"],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    remaining=Counter(sig(t) for t in b.tables if t["rows"])
    shapes=[]
    for table in a.tables:
        rows=table["rows"]
        if not rows:continue
        signature=sig(table);matched=remaining[signature]>0
        if matched:remaining[signature]-=1
        heads=[]
        for i,row in enumerate(rows[:4],1):
            labels=[v.casefold().strip(": ") for _,v in row]
            found=[v for v in labels if v in HEADER_VOCABULARY]
            heads.append({"row":i,"cells":len(row),"known_header_terms":found,"unknown_cells":len(row)-len(found)})
        shapes.append({"rows":len(rows),"width_counts":dict(sorted(Counter(len(row) for row in rows).items())),
                       "complete_table_parity":matched,"header_vocabulary":heads})
    return {"status":"CLOSED_TABLE_DIAGNOSTIC_ONLY","raw_closed_tables":shapes,
            "normalized_closed_tables":len(b.tables),"normalized_unclosed_depth":len(b.stack),
            "complete_raw_tables_matched":sum(t["complete_table_parity"] for t in shapes),
            "complete_raw_tables_unmatched":sum(not t["complete_table_parity"] for t in shapes)}

def normalized_result_probe(raw,normalized,form_digest):
    """Only diagnose observed publisher markup repairs; never retain report rows."""
    require(0<len(raw)<=MAX_RESULT and 0<len(normalized)<=MAX_RESULT,"result byte bound")
    original=Tables();original.feed(raw.decode("utf-8",errors="strict"));original.close()
    require(0<len(original.tables)<=100 and len(original.stack)==2
            and all(t["cell"] is None for t in original.stack),"observed incomplete layout shape")
    repaired=Tables();repaired.feed(normalized.decode("utf-8",errors="strict"));repaired.close()
    require(not repaired.stack and len(repaired.tables)<=100,"normalized table structure")
    def signatures(tables):
        return Counter(hashlib.sha256(json.dumps(t["rows"],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
                       for t in tables if t["rows"])
    before,after=signatures(original.tables),signatures(repaired.tables)
    require(not (before-after),"complete table cell parity")
    result=result_contract(normalized,form_digest)
    result["status"]="NORMALIZED_RESULT_SHAPE_PROBE"
    result["original_response_sha256"]=hashlib.sha256(raw).hexdigest()
    result["original_response_bytes"]=len(raw)
    result["original_closed_table_count"]=len(original.tables)
    result["original_unclosed_table_depth"]=len(original.stack)
    result["complete_raw_table_parity"]=True
    result["publisher_response_is_malformed"]=True
    return result


def result_contract(raw,form_digest):
    require(0<len(raw)<=MAX_RESULT,"result byte bound")
    parser=Tables();parser.feed(raw.decode("utf-8",errors="strict"));parser.close()
    require(not parser.stack and len(parser.tables)<=100,"table structure bound")
    shapes=[]
    for t in parser.tables:
        rows=t["rows"]
        if not rows:continue
        require(len(rows)<=100000,"report row bound")
        first=rows[0];header=[v.casefold() for kind,v in first if kind=="th"]
        words=" ".join(header)
        shapes.append({"rows":len(rows),"first_row_cells":len(first),"first_row_header_cells":len(header),
                       "header_has_deficiency":bool(re.search(r"deficien|citation",words)),
                       "header_has_geography":bool(re.search(r"state|region|jurisdiction",words)),
                       "header_has_provider":bool(re.search(r"provider|hospital|ccn|facility",words)),
                       "header_has_correction":bool(re.search(r"correct",words)),
                       "row_width_counts":dict(sorted(Counter(len(r) for r in rows).items()))})
    digest=hashlib.sha256(raw).hexdigest()
    candidates=[s for s in shapes if s["rows"]>1 and s["header_has_deficiency"]]
    return {"status":"RESULT_CONTRACT_PROBE","source_id":"FS-022","query":{"year_type":"calendar","begin":YEAR,"end":YEAR,
            "uncorrected_only":True},"form_sha256":form_digest,"response_sha256":digest,"response_bytes":len(raw),
            "response_differs_from_form":digest!=form_digest,"tables":shapes,"deficiency_header_candidates":len(candidates),
            "query_submissions":1,"retained_source_rows":0,"azure_writes":0,"public_promotion":False}


def acquire():
    opener=build_opener(NoRedirect(),HTTPCookieProcessor(CookieJar()))
    headers={"Accept":"text/html","User-Agent":"FacilitySignal research qualification"}
    with opener.open(Request(URL,headers=headers),timeout=45) as response:
        require(response.geturl()==URL and response.headers.get_content_type()=="text/html","official report response")
        raw=response.read(MAX_BYTES+1)
    body=form_body(raw)
    req=Request(URL,data=body,headers={**headers,"Content-Type":"application/x-www-form-urlencoded","Referer":URL},method="POST")
    with opener.open(req,timeout=45) as response:
        require(response.geturl()==URL and response.headers.get_content_type()=="text/html","official result response")
        result=response.read(MAX_RESULT+1)
    return result_contract(result,hashlib.sha256(raw).hexdigest())


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--actual",action="store_true",required=True);p.parse_args()
    try:
        print("FACILITYSIGNAL_FS022_RESULT",json.dumps(acquire(),sort_keys=True),flush=True)
    except HTTPError as e:
        print("FACILITYSIGNAL_FS022_HTTP_STOP",e.code,flush=True);raise SystemExit(1)
    except URLError:
        print("FACILITYSIGNAL_FS022_TRANSPORT_STOP",flush=True);raise SystemExit(1)
    except Exception:
        print("FACILITYSIGNAL_FS022_CONTRACT_STOP; no values emitted",flush=True);raise SystemExit(1)
