#!/usr/bin/env python3
"""Read-only aggregate audit of admitted nursing penalty source positions.
Use the exact #610 sealed Pages artifact; do not infer penalty event identity,
current liability, remediation, equipment, or compliance. No private data or writes.
"""
import argparse, collections, datetime, hashlib, json, pathlib, tarfile, zipfile

EXPECTED_ARTIFACT = 'e110e152b1e3bea869d4c040b44c95ecc9a1abfb5ce7328da1bf052a2922cfb2'
EXPECTED_MANIFEST = '509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948'
EXPECTED_SOURCE = '5b2be235e7cfbba04d3a6fb6441b2634aa43d309f4cb61cd247410211207cd01'
PREFIX = './web/cms-nursing-regulatory/'
FIELDS = ['source_ordinal','penalty_date','penalty_type','fine_id','reported_fine_usd','reported_payment_denial_start','reported_denial_days','processing_date']

def sha(b): return hashlib.sha256(b).hexdigest()
def date(v):
    if v is None or v=='': return None
    try: return datetime.date.fromisoformat(v) if isinstance(v,str) and len(v)==10 else None
    except ValueError: return None

def state(v):
    return 'null' if v is None else 'blank' if v=='' else 'present'

def relation(a,b):
    x,y=date(a),date(b)
    if x is None or y is None: return 'missing_or_uninterpretable'
    return 'before' if x<y else 'after' if x>y else 'same'

def audit(path):
    assert sha(path.read_bytes())==EXPECTED_ARTIFACT
    shards={}; manifest=None
    with zipfile.ZipFile(path) as z:
        assert z.namelist()==['artifact.tar']
        with tarfile.open(fileobj=z.open('artifact.tar'),mode='r|*') as t:
            for member in t:
                if member.name==PREFIX+'manifest.json':
                    assert manifest is None
                    raw=t.extractfile(member).read(); assert sha(raw)==EXPECTED_MANIFEST
                    manifest=json.loads(raw)
                elif member.name.startswith(PREFIX+'shards/') and member.name.endswith('.json'):
                    key=pathlib.PurePosixPath(member.name).stem; assert key not in shards
                    raw=t.extractfile(member).read(); shards[key]=(len(raw),sha(raw),json.loads(raw))
    assert manifest and set(shards)==set(manifest['shards']) and len(shards)==415
    source=manifest['sources']['penalties']
    assert source['fields']==FIELDS and source['source_sha256']==EXPECTED_SOURCE and source['source_rows']==15007
    all_rows=[]; providers=set()
    for key,(size,digest,shard) in shards.items():
        pin=manifest['shards'][key]
        assert size==pin['bytes'] and digest==pin['sha256'] and shard['bucket']==key
        assert len(shard['records'])==pin['providers'] and shard['release']==manifest['release']
        subtotal=0
        for ccn,record in shard['records'].items():
            provider=(key.split('-')[0],ccn); assert provider not in providers; providers.add(provider)
            for row in record['penalties']:
                assert len(row)==len(FIELDS)
                all_rows.append((provider,row)); subtotal+=1
        assert subtotal==pin['rows']['penalties']
    assert len(providers)==manifest['provider_records']==14686
    assert len(all_rows)==15007 and sorted(row[0] for _,row in all_rows)==list(range(1,15008))
    by_type=collections.Counter(); by_provider=collections.defaultdict(set); fine_ids=collections.defaultdict(list)
    by_date=collections.defaultdict(list); exact_except_ordinal=collections.Counter(); field_states=collections.defaultdict(collections.Counter)
    denial_start_vs_penalty=collections.Counter(); penalty_vs_processing=collections.defaultdict(collections.Counter)
    denial_duration=collections.Counter()
    for provider,row in all_rows:
        ordinal,pdate,typ,fid,amount,start,days,processing=row
        by_type[typ]+=1; by_provider[typ].add(provider); by_date[provider,pdate].append(typ)
        exact_except_ordinal[provider,tuple(row[1:])]+=1
        for field,value in zip(FIELDS,row):field_states[typ][field+':'+state(value)]+=1
        penalty_vs_processing[typ][relation(pdate,processing)]+=1
        if state(fid)=='present':fine_ids[fid].append((provider,pdate,typ,amount))
        if typ=='Payment Denial':
            denial_start_vs_penalty[relation(start,pdate)]+=1
            denial_duration['missing' if days is None or days=='' else 'nonpositive' if isinstance(days,(float,int)) and days<=0 else 'positive' if isinstance(days,(float,int)) else 'non_numeric']+=1
    shared=[v for v in fine_ids.values() if len(v)>1]
    dup=[n for n in exact_except_ordinal.values() if n>1]
    mixed=[v for v in by_date.values() if len(set(v))>1]
    return {'status':'ADMITTED_PENALTY_IDENTITY_AND_DATE_CONTEXT_AUDITED_NOT_EVENT_LINKED','source_commit':'4647abd543adf227b190058425ece65683f27876','run':48011274814,'artifact_id':16146832101,'artifact_sha256':EXPECTED_ARTIFACT,'manifest_sha256':EXPECTED_MANIFEST,'source':source,'shards_verified':len(shards),'provider_directory_records':len(providers),'source_ordinal_complete_unique':True,'rows_by_type':dict(by_type),'providers_with_penalty_by_type':{k:len(v) for k,v in by_provider.items()},'field_states_by_type':{k:dict(v) for k,v in field_states.items()},'fine_id_present_rows':sum(map(len,fine_ids.values())),'fine_id_distinct_literals':len(fine_ids),'fine_id_repeated_groups':len(shared),'fine_id_repeated_rows':sum(map(len,shared)),'fine_id_repeated_groups_multiple_providers':sum(len({x[0] for x in v})>1 for v in shared),'fine_id_repeated_groups_multiple_dates':sum(len({x[1] for x in v})>1 for v in shared),'fine_id_repeated_groups_multiple_amounts':sum(len({x[3] for x in v})>1 for v in shared),'exact_duplicate_payload_groups_excluding_ordinal':len(dup),'exact_duplicate_payload_rows_excluding_ordinal':sum(dup),'provider_penalty_date_groups':len(by_date),'provider_penalty_date_groups_multiple_rows':sum(len(v)>1 for v in by_date.values()),'provider_penalty_date_groups_mixed_type':len(mixed),'provider_penalty_date_mixed_type_rows':sum(map(len,mixed)),'denial_start_relative_to_penalty_date':dict(denial_start_vs_penalty),'reported_denial_days':dict(denial_duration),'penalty_date_relative_to_processing_by_type':{k:dict(v) for k,v in penalty_vs_processing.items()},'limitations':['All counts describe one already-admitted historical projection; not original raw CSV or current inventory.','Preserve all source ordinals and literal fields. Neither shared date nor repeated fine ID proves event identity; do not infer unique penalties, outstanding liability, served denial intervals or current compliance.','No new acquisition, source admission, Azure writes or UI change.']}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('artifact',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);a=p.parse_args();a.output.write_text(json.dumps(audit(a.artifact),indent=2,sort_keys=True)+'\n');print(a.output.read_text())
