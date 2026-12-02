"""OIG CIA index first-page exact institutional candidate qualification.
No source names, addresses, links, titles or individual records are retained.
Only same-name, same-city, same-state hospital/nursing directory candidates.
"""
import collections
import hashlib
import json
import pathlib
import re
import urllib.error
import urllib.request
from scripts.probe_oig_cia_index import URL, LIMIT, META, Visible, qualify, ContractError, NoRedirect

DIRECTORIES = {
    "hospital": ("2026-11-12", 5435, "b0f0c73946064b5cb754912f685d2fcf975fb02b"),
    "nursing": ("2026-10-28", 14686, "35274944fb33e1a617b6e029e8c1a837f3ad97ad"),
}
LOCATION = re.compile(r"([A-Za-z][A-Za-z .'-]{0,79}),\s*([A-Z]{2})\s*•?\s*")
MIXED = re.compile(r"\b(?:dr\.?|m\.?d\.?|d\.?o\.?|d\.?d\.?s\.?|dba|d/b/a|and)\b|;", re.I)

def norm(value):
    return " ".join(value.casefold().split())

def directory_index(payloads):
    index = collections.defaultdict(set)
    evidence = {}
    for source, (release, count, git_sha) in DIRECTORIES.items():
        raw=payloads[source]
        blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        if blob!=git_sha:
            raise ContractError("directory_git_blob")
        d=json.loads(raw)
        if d.get("source")!=source or d.get("release")!=release or d.get("row_count")!=count or len(d.get("records",[]))!=count:
            raise ContractError("directory_scope")
        evidence[source]={"release":release,"rows":count,"git_blob":blob,"sha256":hashlib.sha256(raw).hexdigest()}
        for row in d["records"]:
            name,city,state,ccn=(row.get(k) for k in ("name","city","state","ccn"))
            if not all(isinstance(x,str) and x.strip() for x in (name,city,state,ccn)):
                continue
            if not re.fullmatch(r"[A-Z]{2}",state) or not re.fullmatch(r"[0-9]{6}",ccn):
                continue
            index[(norm(name),norm(city),state)].add((source,ccn))
    return index,evidence

class Cards(Visible):
    def __init__(self):
        super().__init__()
        self.cards=[]
        self.current=None
        self.in_title=False
    def handle_starttag(self,tag,attrs):
        super().handle_starttag(tag,attrs)
        if not self.skip and tag=="h2":
            if self.in_title:
                raise ContractError("nested_heading")
            self.current=[[],[]]
            self.cards.append(self.current)
            self.in_title=True
    def handle_endtag(self,tag):
        if not self.skip and tag=="h2":
            self.in_title=False
        super().handle_endtag(tag)
    def handle_data(self,data):
        super().handle_data(data)
        if not self.skip and self.current is not None:
            self.current[0 if self.in_title else 1].append(data)

def classify(title, location, index):
    if not title or MIXED.search(title):
        return "mixed_or_unqualified_title"
    match=LOCATION.fullmatch(location.strip())
    if not match:
        return "non_single_location"
    city,state=match.groups()
    candidates=index.get((norm(title),norm(city),state),set())
    return "single_exact_directory_candidate" if len(candidates)==1 else "multiple_directory_candidates" if candidates else "no_exact_directory_candidate"

def compare(raw,index):
    baseline=qualify(raw,page=1)
    if (baseline["catalog_advertised_count"],baseline["page_first"],baseline["page_last"])!=(334,1,20):
        raise ContractError("catalog_scope")
    p=Cards()
    p.feed(raw.decode("utf-8",errors="strict"))
    p.close()
    counts=collections.Counter()
    for title_parts,body_parts in p.cards:
        body=" ".join(" ".join(body_parts).split())
        matches=list(META.finditer(body))
        if not matches:
            continue
        if len(matches)!=1:
            raise ContractError("card_metadata_count")
        title=" ".join(" ".join(title_parts).split())
        m=matches[0]
        counts[classify(title,body[:m.start()],index)]+=1
    if sum(counts.values())!=20:
        raise ContractError("card_reconciliation")
    return {"status":"PASS","scope":"first_page_exact_institutional_candidate_aggregate",
            "source_sha256":baseline["source_sha256"],"source_bytes":baseline["source_bytes"],
            "counts":dict(sorted(counts.items())),"page_observations":20,
            "retained_rows":0,"retained_names":0,"confirmed_organization_links":0,
            "confirmed_provider_links":0,"confirmed_property_links":0,"azure_writes":0,"public_promotion":False}

def main():
    try:
        payloads={s:pathlib.Path("web/public-directory",s+".json").read_bytes() for s in DIRECTORIES}
        index,evidence=directory_index(payloads)
        opener=urllib.request.build_opener(NoRedirect())
        with opener.open(urllib.request.Request(URL,headers={"Accept":"text/html"}),timeout=25) as response:
            if response.geturl()!=URL or response.headers.get_content_type()!="text/html":
                raise ContractError("content_type_or_url")
            raw=response.read(LIMIT+1)
        print(json.dumps({**compare(raw,index),"directory_evidence":evidence},sort_keys=True))
    except urllib.error.HTTPError as exc:
        print(json.dumps({"status":"STOP","http_status":exc.code,"azure_writes":0}))
        return 1
    except (ContractError,urllib.error.URLError,TimeoutError,OSError,ValueError,KeyError,TypeError):
        print(json.dumps({"status":"STOP","reason":"institutional_contract_or_transport","azure_writes":0}))
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
