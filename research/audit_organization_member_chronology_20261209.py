"""Generate detached real-member date oracle from the hash-pinned public packs."""
import json
import sys
from datetime import date
from hashlib import sha256
from pathlib import Path

WEB=Path(sys.argv[1])
OUT=Path(sys.argv[2])
def read(file,pin):
    raw=file.read_bytes()
    if sha256(raw).hexdigest()!=pin:
        raise ValueError("Unexpected original source bytes: "+str(file))
    return json.loads(raw)

root=WEB/"cms-nursing-regulatory"
manifest=read(root/"manifest.json","509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948")
chains=read(WEB/"nursing-chain-evidence.json","93c9c581f78511e79a22255524c14f2b34a62545598a8633eea6bb6efab22322")
members=sorted(r[0] for r in chains["members"] if r[1:]==["AZ","507"])
def bucket(ccn): return f"AZ-{sum(map(ord,ccn))%8}"
sources={b:read(root/"shards"/(b+".json"),manifest["shards"][b]["sha256"])["records"] for b in sorted(set(map(bucket,members)))}
records={m:sources[bucket(m)][m] for m in members}
assert len(records)==40 and len(sources)==8
axes={"survey_dates":["survey_date"],"health_citations":["survey_date","reported_correction_date"],"fire_citations":["survey_date","reported_correction_date"],"survey_summary":["health_survey_date","fire_survey_date"],"penalties":["penalty_date","reported_payment_denial_start"]}
def date_ok(x):
    try: return date.fromisoformat(x).isoformat()==x
    except (ValueError,TypeError): return False
cases=[]
empty=[]
for family,fields in axes.items():
    for field in fields:
        axis=family+":"+field
        i=manifest["sources"][family]["fields"].index(field)
        union=[r[i] for v in records.values() for r in v[family] if date_ok(r[i])]
        if not union: empty.append(axis)
        last=max(union,default="2000-01-01")
        for ccn,record in records.items():
            obs=[r[i] for r in record[family]]
            for mode,bound in [("",last),("",""),("undated","")]:
                n=sum((not date_ok(x)) if mode else date_ok(x) and (not bound or x==bound) for x in obs)
                cases.append((ccn,{"od_axis":axis,"od_from":bound,"od_to":bound,"od_mode":mode},{"matching":n,"missing":sum(not date_ok(x) for x in obs),"retained":len(obs)}))
assert len(cases)==1080
OUT.write_text(json.dumps({"records":records,"cases":cases},separators=(",",":")),encoding="utf-8")
fire=[r[0] for v in records.values() for r in v["fire_citations"] if date_ok(r[0])]
assert len(fire)==199 and max(fire)=="2026-05-22" and fire.count(max(fire))==2
print(json.dumps({"status":"PASS","shards":len(sources),"members":len(members),"fire_dates":len(fire),"latest_fire_date":max(fire),"latest_fire_references":fire.count(max(fire)),"axes_without_a_dated_row":empty,"cases":len(cases)},sort_keys=True))
