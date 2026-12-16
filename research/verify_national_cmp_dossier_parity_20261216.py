#!/usr/bin/env python3
"""Audit public exact historical enforcement-to-notice coverage without contacting a provider.

Usage: python research/verify_national_cmp_dossier_parity_20261216.py PAGE_TAR PRODUCT_JS
Requires the sealed, already-public Pages artifact 17053706406 (run 49908535023).
Pass the exact candidate product JS separately when checking a later revision.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import subprocess
import tarfile

TAR = "3a6d8d2c60bcb8565bb91a2f462045c80f5a296f3c1f323add5c64ddff09599e"
HPT = "cms-hpt-enforcement"
CMP = "cms-cmp-notice-index"
def sha(data):
    return sha256(data).hexdigest()

def report(archive, js):
    with archive.open("rb") as r:
        assert file_digest(r, "sha256").hexdigest() == TAR
    js_bytes = js.read_bytes()
    app = js_bytes.decode()
    assets = {}
    with tarfile.open(archive) as t:
        wanted = [x for x in t.getmembers() if x.isfile() and x.name.startswith((f"./web/{HPT}/", f"./web/{CMP}/"))]
        for x in wanted:
            assert x.name not in assets
            assets[x.name.removeprefix("./web/")] = t.extractfile(x).read()
    get = lambda name: json.loads(assets[name])
    h, c = [get(f"{k}/manifest.json") for k in (HPT,CMP)]
    for key, pin in [(HPT,"hptPin"),(CMP,"cmpPin")]:
        actual = sha(assets[f"{key}/manifest.json"])
        assert re.search(rf"const {pin}=\"{actual}\"",app), f"{key} manifest not pinned by exact product JavaScript"
    assert c["source"]["hpt_manifest_sha256"]==sha(assets[f"{HPT}/manifest.json"])
    rows, grouped = {}, defaultdict(list)
    def shard(root, tag, spec):
        raw = assets[f"{root}/shards/{tag}.json"]
        assert (len(raw),sha(raw))==(spec["bytes"],spec["sha256"])
        s=json.loads(raw)
        assert len(s["rows"])==spec["rows"]
        return s
    for state,spec in h["shards"].items():
        s=shard(HPT,state,spec)
        assert s["state"]==state and s["source_sha256"]==h["source"]["source_sha256"]
        for a in s["rows"]:
            assert a[0] not in rows and a[6].strip().upper()==state
            rows[a[0]]=a
            if a[9]=="CMP Notice" and len(a[13])==1:
                grouped[tuple(a[13][0])].append(a)
    cs=shard(CMP,"notices",c["shards"]["notices"])
    assert cs["source_sha256"]==c["source"]["source_sha256"]
    refs=[dict(ordinal=row[0],reference=i,label=row[1],day=r[0],state=r[1],actions=r[2],candidate=r[3])
          for row in cs["rows"] for i,r in enumerate(row[4],1)]
    pairs=[(o,r) for r in refs for o in r["actions"]]
    assert len({o for o,_ in pairs})==len(pairs)
    for o,r in pairs:
        a=rows[o]
        assert (a[9],a[10]," ".join(a[3].split()).lower())==("CMP Notice",r["day"]," ".join(r["label"].split()).lower())
        if r["candidate"] is not None:
            assert a[13]==[r["candidate"]]
    eligible={(o,r["ordinal"],r["reference"],tuple(r["candidate"])) for o,r in pairs if r["candidate"] is not None}
    assert eligible=={(5767,22,1,("hospital","AL","010138"))}
    start=app.index("const cmpActionPointers=")
    constants=app[start:app.index("});",start)+3]
    start=app.index("function cmpReferenceForExactAction")
    functions=app[start:app.index("async function appendHospitalDossierCmpEvidence",start)]
    start=app.index("const hptDisplayName=")
    helpers=app[start:app.index("const hptMatch=",start)]
    payload={"functions":constants+helpers+functions,"grouped":[[list(key),data] for key,data in grouped.items()],"actions":[a for a in rows.values() if a[9]=="CMP Notice"],"refs":refs}
    script=r"""
const assert=require('node:assert/strict'), fs=require('node:fs'),vm=require('node:vm');
const {functions,grouped,actions,refs}=JSON.parse(fs.readFileSync(0,'utf8'));
const fiscalDate=s=>typeof s==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(s);
const x=vm.runInNewContext(functions+'\n;({hospitalDossierCmpEvidence,cmpReferenceForExactAction})',{fiscalDate});
let actual=[];
for(const [[source,state,ccn],rows] of grouped){
 const data=x.hospitalDossierCmpEvidence(rows,{source,state,ccn},refs);
 for(const v of data)if(v.ref)actual.push([v.action[0],v.ref.ordinal,v.ref.reference,[source,state,ccn]]);
}
assert.deepEqual(JSON.parse(JSON.stringify(actual)),[[5767,22,1,['hospital','AL','010138']]]);
assert.equal(actions.filter(a=>x.cmpReferenceForExactAction(a,refs)).length,17);
const a=actions.find(a=>a[0]===5767),ref=refs.find(r=>r.ordinal===22);
const provider={source:'hospital',state:'AL',ccn:'010138'};
const invalid=[
 [[a],refs, {...provider,state:'TX'}],
 [[a],refs, {...provider,ccn:'010139'}],
 [[a],refs, {...provider,source:'long-term-hospital'}],
 [[Object.assign([...a],{13:[...a[13],['hospital','AL','010139']]})],refs,provider],
 [[a],[...refs,ref],provider],
 [[a],refs.map(r=>r===ref?{...r,candidate:['hospital','AL','010139']}:r),provider],
 [[a],refs.map(r=>r===ref?{...r,day:'2025-02-28'}:r),provider],
 [[a],refs.map(r=>r===ref?{...r,label:'Different hospital'}:r),provider],
 [[a],refs.map(r=>r===ref?{...r,actions:[5767,5753]}:r),provider]];
for(const [acts,list,p] of invalid) assert(!x.hospitalDossierCmpEvidence(acts,p,list).some(e=>e.ref));
console.log(JSON.stringify({actual,dossier_negative_controls:invalid.length}));
"""
    control=json.loads(subprocess.run(["node","-e",script],input=json.dumps(payload),text=True,check=True,stdout=subprocess.PIPE).stdout)
    cat=Counter(a[9] for a in rows.values())
    assert len(rows)==13355 and len(h["shards"])==53 and cat["CMP Notice"]==29
    assert len(cs["rows"])==28 and len(refs)==29 and len(pairs)==17
    return dict(pages_tar_sha256=TAR,product_js_sha256=sha(js_bytes),hpt_shards=len(h["shards"]),hpt_actions=len(rows),
                cmp_notice_actions=cat["CMP Notice"],cmp_index_rows=len(cs["rows"]),notice_references=len(refs),
                one_exact_action=len(pairs),exact_dossier_pairs=control["actual"],dossier_negative_controls=control["dossier_negative_controls"],
                unique_provider_cmp_actions=sum(map(len,grouped.values())))
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("pages",type=Path)
    ap.add_argument("product_js",type=Path)
    args=ap.parse_args()
    print(json.dumps(report(args.pages,args.product_js),indent=2))
