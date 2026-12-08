"""Qualify bounded reuse of original CMS context; create no public admission."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile
from scripts.verify_nursing_original_indicator_candidate import ARCHIVE_PIN, MEMBERS, ROOT, demand, digest

DIRECTORY_PIN="36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce"
INDICATOR_PIN="6f0d681136bbc2c68b5f4faeb14621ac8bddc30fb0589daecd43cfca8751c774"
CONTEXT_SIDECAR_PIN="6a5eab110c19398951e70edb18a1d5f61181726ef84b44d7639c81664de1e020"
CONTEXT_SIDECAR_BYTES=2022
BASE_FIELDS=("Provider Address","City/Town","ZIP Code","Location","Processing Date")
SERVING_LIMIT="Reproduces one exact source edition only; labels are source literals, not verified property, interpretation of footnote, or current compliance."

def verify_context_sidecar(raw):
    """Require exact qualified October context bytes before reading or writing."""
    demand(len(raw)==CONTEXT_SIDECAR_BYTES and digest(raw)==CONTEXT_SIDECAR_PIN,
           "context sidecar changed")
    return json.loads(raw)

def verify_context_readback(raw, expected):
    verify_context_sidecar(raw)
    demand(raw==expected,"context sidecar differs from regenerated source literals")

def exact_flags(family,row):
    field="Survey Footnote" if family=="health_citations" else "Tag Version"
    x=row[field]
    demand(x in ("","29") if family=="health_citations" else x=="New","new edition or out-of-domain original literal")
    return field,x

def context(provider,positions,family,ordinal):
    st=provider["state"]
    address,city,zip_code=(provider[key] for key in ("address","city","zip"))
    demand(all(type(v) is str for v in (address,city,zip_code,st)),"original location strings required")
    field="Survey Footnote" if family=="health_citations" else "Tag Version"
    version=("29" if ordinal in positions else "") if family=="health_citations" else "New"
    return dict(zip((*BASE_FIELDS,field),(address,city,zip_code,",".join((address,city,st,zip_code)),"2026-10-01",version)))

def visit(z,member,pin,callback):
    with z.open(member) as f:
        demand(hashlib.file_digest(f,"sha256").hexdigest()==pin,"wrong source member")
    with io.TextIOWrapper(z.open(member),encoding="utf-8-sig",newline="") as f:
        for ordinal,r in enumerate(csv.DictReader(f,strict=True),1):callback(ordinal,r)

def qualify(path,indicators):
    with path.open("rb") as f:demand(hashlib.file_digest(f,"sha256").hexdigest()==ARCHIVE_PIN,"wrong original archive")
    directory=(ROOT/"web/public-directory/nursing.json").read_bytes()
    demand(digest(directory)==DIRECTORY_PIN,"wrong directory edition")
    by_key={(x["ccn"],x["state"]):x for x in json.loads(directory)["records"]}
    demand(len(by_key)==14686,"directory coverage")
    demand(digest((indicators/"manifest.json").read_bytes())==INDICATOR_PIN,"wrong priority companion")
    sparse=set()
    with ZipFile(path) as z:
        def select(ordinal,r):
            if exact_flags("health_citations",r)[1]:
                sparse.add(ordinal)
        name,pin,_=MEMBERS["health_citations"]
        visit(z,name,pin,select)
        demand(len(sparse)==194,"health sparse literal scope")
        reports={}
        for family,(name,pin,expected) in MEMBERS.items():
            totals={"rows":0,"zip_leading_zero":0}; readback=hashlib.sha256()
            def match(ordinal,r):
                key=(r["CMS Certification Number (CCN)"],r["State"])
                demand(key in by_key,"exact archived CCN/state mismatch")
                projected=context(by_key[key],sparse,family,ordinal)
                demand(all(r[k]==v for k,v in projected.items()),"source context reconstruction mismatch")
                readback.update(json.dumps([ordinal,*projected.values()],ensure_ascii=False,separators=(",",":")).encode()+b"\n")
                totals["rows"]+=1;totals["zip_leading_zero"]+=r["ZIP Code"].startswith("0")
            visit(z,name,pin,match)
            demand(totals["rows"]==expected,"wrong source coverage")
            reports[family]={**totals,"matched_original_context_cells":expected*6,"direct_row_stream_sha256":readback.hexdigest()}
    receipt={"status":"ORIGINAL_CONTEXT_FULL_RECONCILIATION_OFFLINE_NOT_ADMITTED",
             "archive_sha256":ARCHIVE_PIN,"directory_sha256":DIRECTORY_PIN,"priority_companion_sha256":INDICATOR_PIN,
             "per_family":reports,"source_field_pairs":24,"raw_records_in_receipt":0,
             "health_literal_29_rows":len(sparse),"conditions":["All context cells equal original CSV literal bytes as parsed; no claim that a future edition is identical.","No geographic point or building inference; comma-assembled Location is only source text.","No change in public admission, clinical inference, score, Azure inventory or storage."],
             "publication_authorized":False}
    body={"schema_version":1,"scope":SERVING_LIMIT,"directory_sha256":DIRECTORY_PIN,"priority_companion_sha256":INDICATOR_PIN,
          "release":"2026-10-28","archive_sha256":ARCHIVE_PIN,"processing_date_literal":"2026-10-01","fire_tag_version_literal":"New",
          "health_survey_footnote_literal":"29","health_survey_footnote_ordinals":sorted(sparse),
          "location_format":"address,city,state,zip without inserted spaces"}
    return receipt,body

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("archive",type=Path);p.add_argument("indicators",type=Path)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--offline-sidecar",type=Path)
    mode.add_argument("--verify-sidecar",type=Path,help="Read-only exact sidecar verification against regenerated source literals")
    a=p.parse_args()
    if a.offline_sidecar:
        demand(not a.offline_sidecar.resolve().is_relative_to(ROOT),"sidecar must stay outside the repository")
    receipt,body=qualify(a.archive,a.indicators)
    if a.offline_sidecar or a.verify_sidecar:
        raw=(json.dumps(body,ensure_ascii=True,separators=(",",":"),sort_keys=True)+"\n").encode()
        verify_context_sidecar(raw)
        if a.offline_sidecar:
            with a.offline_sidecar.open("xb") as out: out.write(raw)
            verify_context_readback(a.offline_sidecar.read_bytes(),raw)
            receipt["offline_sidecar"]={"bytes":len(raw),"sha256":digest(raw)}
        else:
            observed=a.verify_sidecar.read_bytes()
            verify_context_readback(observed,raw)
            receipt["offline_sidecar_readback"]={"bytes":len(observed),"sha256":digest(observed)}
    print(json.dumps(receipt,indent=2,sort_keys=True))
