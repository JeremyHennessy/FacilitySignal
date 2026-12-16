"""Reconcile the two admitted hospital financial projections with exact fiscal survey rows."""
from pathlib import Path
import datetime as dt, hashlib, json, subprocess, sys
from collections import Counter

if not __debug__ or len(sys.argv)!=2:
    raise SystemExit("Run with assertions enabled and one extracted public Pages root")
root=Path(sys.argv[1])
js=(root/'product/product.js').read_text()
# Execute only reviewed public product bytes. New editions require a fresh review.
assert hashlib.sha256((root/'product/product.js').read_bytes()).hexdigest() in {
    '6a1e9be2acf0c0aaddb762b5e48d36a6d5714b39f094afd063252665a884c280',
    'fc59de7cf7d583fca8d8d721844b64beccb50386a44138b9b65f0d153f01f52a',
}
def read(path, pin=None):
    raw=(root/'web'/path).read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    assert digest==pin if pin else digest in js, path
    return json.loads(raw)
base=read('hcris-capacity/hospital.json')['records']
detail=read('cms-hospital-fiscal-detail/statement.json')['records']
cost=read('cms-hospital-fy2024/property-periods.json')['records']
manifest=read('cms-qcor-hospital/manifest.json')
source=manifest['source']['source_sha256']
assert source in js
index={}
for bucket,pin in manifest['shards'].items():
    pack=read('cms-qcor-hospital/shards/'+bucket+'.json',pin['sha256'])
    assert pack['bucket']==bucket and pack['source_sha256']==source
    assert len(pack['records'])==pin['provider_keys']
    assert sum(len(v['rows']) for v in pack['records'].values())==pin['rows']
    for ccn,rec in pack['records'].items():
        k=bucket[:2],ccn
        assert k not in index and bucket==k[0]+'-'+str(sum(map(ord,ccn))%8)
        index[k]=rec
counts=Counter()
expected={}
providers=set()
ordinals=set()
for r,a,b in zip(base,cost,detail,strict=True):
    key,ccn,state,start,end=identity=[r[k] for k in ('report_key','ccn','state','period_begin','period_end')]
    assert identity==a[0]==b[0] and key not in expected
    assert len(a[1])==16 and len(b[1])==22
    counts['reported_cost']+=sum(x is not None for x in a[1])
    counts['reported_detail']+=sum(x is not None for x in b[1])
    rec=index.get((state,ccn))
    if not rec:
        counts['no_record']+=1
        expected[key]=[]
        continue
    if rec['directory_sources']!=['hospital']:
        counts['ambiguous']+=1
        expected[key]=None
        continue
    lo,hi=map(dt.date.fromisoformat,(start,end))
    rows=[z for z in rec['rows'] if z[2] and lo<=dt.date.fromisoformat(z[2])<=hi]
    expected[key]=[z[0] for z in rows]
    counts['matched' if rows else 'outside_period']+=1
    if rows:
        providers.add((state,ccn))
        counts.update(z[7] for z in rows)
        ordinals.update(expected[key])
assert len(expected)==3561 and expected['792103']==list(range(180295,180300))
node="""
const fs=require('node:fs'),root=process.argv[1],read=p=>JSON.parse(fs.readFileSync(root+'/web/'+p+'.json'));
const js=fs.readFileSync(root+'/product/product.js','utf8');
const run=new Function('return (function(){'+js.match(/^function fiscalDate.*$/m)[0]+'\\n'+js.match(/^function nursingRegulatoryBucket.*$/m)[0]+'\\n'+js.match(/^function periodSurveyRows[^]*?^}/m)[0]+';return {periodSurveyRows,nursingRegulatoryBucket}})()')();
const cache={},result={},m=read("cms-qcor-hospital/manifest");
for(const r of read('hcris-capacity/hospital').records){
 const k=run.nursingRegulatoryBucket(r.ccn,r.state);
 const record=m.shards[k]?(cache[k]??=read('cms-qcor-hospital/shards/'+k)).records[r.ccn]:null;
 const rows=run.periodSurveyRows(record,r);
 result[r.report_key]=rows===null?null:rows.map(row=>row[0]);
}
console.log(JSON.stringify(result));
"""
assert json.loads(subprocess.check_output(['node','-e',node,str(root)]))==expected
assert len(providers)==1579 and len(ordinals)==9420 and len(manifest['shards'])==420
assert counts==Counter(reported_cost=43931, reported_detail=61138, no_record=140,
                       outside_period=1831, matched=1587, memo=3665, tag=5755, ambiguous=3)
print(json.dumps(dict(counts, matched_providers=len(providers), unique_rows=len(ordinals),
                      shards=len(manifest["shards"]), reports=len(expected)), sort_keys=True))
