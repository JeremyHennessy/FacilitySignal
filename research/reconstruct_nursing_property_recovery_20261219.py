import hashlib,json,sys
from collections import defaultdict,Counter
from pathlib import Path
from zipfile import ZipFile
from datetime import date

p=Path(sys.argv[1])
w=p/'runtime'/'web'
input=json.loads((p/'base.json').read_bytes())
by_group={**input['base']['groups'],**input['additions']}
by_tag={tag:k for k,v in by_group.items() for tag in v}
assert len(by_group)==17 and len(by_tag)==69 and 'F0880' not in by_tag
with ZipFile(p/'original.zip') as z:
    assert z.testzip() is None
    manifest=json.loads(z.read('regulatory-pages-manifest.json'))
sealed={x['path']:x for x in manifest['files']}
pins=0
for file in sorted((w/'cms-nursing-regulatory').rglob('*.json'))+sorted((w/'public-directory').rglob('*.json'))+[w/'hcris-capacity'/'snf.json']:
    rel=file.relative_to(w.parent).as_posix()
    b=file.read_bytes()
    assert len(b)==sealed[rel]['bytes'] and hashlib.sha256(b).hexdigest()==sealed[rel]['sha256'], rel
    pins+=1

assert sealed['web/cms-nursing-regulatory/manifest.json']['sha256']=='509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948'
assert sealed['web/hcris-capacity/snf.json']['sha256']=='fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f'
pack=json.loads((w/'cms-nursing-regulatory'/'manifest.json').read_bytes())
periods=defaultdict(list)
for x in json.loads((w/'hcris-capacity'/'snf.json').read_bytes())['records']:
    periods[(x['state'],x['ccn'])].append((date.fromisoformat(x['period_begin']),date.fromisoformat(x['period_end']),x['report_key']))
groups=defaultdict(lambda:{'providers':set(),'days':Counter()})
fiscal=Counter();report_keys=set()
providers=set();clinical=0;population=0
for bucket, expected in pack['shards'].items():
    payload=(w/'cms-nursing-regulatory'/'shards'/f'{bucket}.json').read_bytes()
    assert hashlib.sha256(payload).hexdigest()==expected['sha256'],bucket
    for ccn,x in json.loads(payload)['records'].items():
        key=(bucket[:2],ccn)
        assert key not in providers
        providers.add(key)
        for family in ('health_citations','fire_citations'):
            for row in x[family]:
                population+=1
                raw,_,tag,*_=row
                if tag=='F0880':
                    assert family=='health_citations'
                    clinical+=1
                if tag not in by_tag:
                    continue
                assert (family=='health_citations') == tag.startswith('F')
                day=date.fromisoformat(raw)
                for topic in (tag,by_tag[tag],'any_selected_tag'):
                    record=groups[topic]
                    record['providers'].add(key)
                    record['days'][raw]+=1
                hits=[key for lo,hi,key in periods[(bucket[:2],ccn)] if lo<=day<=hi]
                assert len(hits)<=1
                if hits:
                    fiscal['added' if by_tag[tag] in input['additions'] else 'prior']+=1
                    report_keys.add(hits[0])
summary={k:{'providers':len(x['providers']),'rows':sum(x['days'].values()),'first':min(x['days']),'last':max(x['days'])} for k,x in groups.items()}
assert set(summary)=={'any_selected_tag'}|set(by_group)|set(by_tag)
assert all(summary[k]==x for k,x in input['base']['selected'].items() if k!='any_selected_tag')
assert population==619069 and fiscal['prior']==14526
(p/'national-expected.json').write_text(json.dumps({'nursing_infrastructure_and_operating_periods_20261214':{'evidence':{'public_tag_review':{'groups':by_group,'selected':summary}}}},sort_keys=True)+'\n')
print(json.dumps({'pack_shards':len(pack['shards']),'exact_failed_prepare_seal_matches':pins,'population':population,'clinical_F0880_outside_property':clinical,'eligible_property':summary['any_selected_tag'],'fiscal':dict(fiscal),'distinct_reports':len(report_keys)},sort_keys=True))
