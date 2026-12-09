"""Strict public-source code audit; only aggregate output, no seed or private source."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json, sys

ROOT=Path(sys.argv[1])
mraw=(ROOT/'manifest.json').read_bytes()
pin='509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948'
assert sha256(mraw).hexdigest()==pin
m=json.loads(mraw)
families=('health_citations','fire_citations')
scope_ix={f:m['sources'][f]['fields'].index('scope_severity') for f in families}
cells={f:Counter() for f in families}
values={f:Counter() for f in families}
seen=set()
for bucket,p in m['shards'].items():
 raw=(ROOT/'shards'/(bucket+'.json')).read_bytes()
 assert len(raw)==p['bytes'] and sha256(raw).hexdigest()==p['sha256']
 shard=json.loads(raw)['records']
 for ccn, record in shard.items():
  key=(bucket.split('-')[0],ccn);assert key not in seen;seen.add(key)
  for f in families:
   for row in record[f]:
    raw=row[scope_ix[f]]
    if type(raw) is str and len(raw)==1 and raw in 'BCDEFGHIJKL':
     kind='exact_grid_letter'
    elif raw is None or raw=='':
     kind='empty'
    else:
     kind='unmapped_literal'
    cells[f][kind]+=1
    values[f][json.dumps(raw)]+=1
assert len(seen)==m['provider_records']==14686
assert {f:sum(cells[f].values()) for f in families}=={'health_citations':418682,'fire_citations':200387}
result={'release':m['release'],'public_manifest_sha256':pin,'shards':len(m['shards']),'exact_provider_state_ccn_records':len(seen),'source_identifiers':{f:m['sources'][f].get('dataset') for f in families},'code_coverage':cells,'literal_value_counts':values}
print(json.dumps(result,indent=2))
