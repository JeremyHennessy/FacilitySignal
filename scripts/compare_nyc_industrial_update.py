"""Reconcile the single FS-185 delta from publisher review 49538294192. No source values leave the runner."""
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
from scripts import building_evidence_changes as b
from build_combined import require

source='FS-185'
expected=1797299053
observed=dict(prior_rows=578,current_rows=578,unchanged=577,previously_only=1,currently_only=1,affected_keys=1)

def index(rows):
    result={}
    for building,fields in rows:
        identity=(building,*fields[:2])
        require(all(identity) and identity not in result,'unresolved request or application')
        result[identity]=fields
    return result

def run():
    require('AZURE_STORAGE_KEY' not in os.environ,'read-only publisher access')
    b.gate.policy()
    doc=b.published()
    definitions=b.w.scope()[source]
    view=b.w.city.describe(source)
    b.w.metadata(source,view,definitions)
    require(view['rowsUpdatedAt']==expected and view['dataset']=='5mxc-f32z','publisher revision changed')
    columns=b.projection.HEADERS[source]
    require(columns[:2]==['requestid','applicationid'],'identifier columns')
    previous=list(b.prior_rows(doc,source))
    latest=list(b.property_rows(doc,source,definitions,view))
    require(b.compare(previous,latest)==observed,'change set drift')
    before,after=index(previous),index(latest)
    shared=before.keys()&after.keys()
    changed=Counter(field for key in shared for field,x,y in zip(columns,before[key],after[key],strict=True) if x!=y)
    changed_rows=sum(before[key]!=after[key] for key in shared)
    require(changed_rows+len(before)-len(shared)==1,'unexpected correction count')
    out=dict(source=source,dataset=view['dataset'],observed_revision=expected,prior=b.gate.DIGEST,
             observed_utc=datetime.now(timezone.utc).isoformat(),counts=observed,matched_keys=len(shared),
             distinct_key=['building_and_lot','requestid','applicationid'],
             changed_rows=changed_rows,changed_fields=dict(changed),new_keys=len(after.keys()-shared),
             missing_keys=len(before.keys()-shared),columns=columns,
             retained_fields_sha256=sha256(b.w.encode(sorted(latest))).hexdigest(),
             raw_rows=0,publication=False,azure_writes=0)
    path=Path(os.environ['RUNNER_TEMP'])/'industrial-change.json'
    with path.open('x') as f:
        json.dump(out,f,sort_keys=True,indent=2)

if __name__=='__main__':
    run()
