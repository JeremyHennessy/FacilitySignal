"""Compare publisher editions with the pinned institutional evidence. Never advance customer data."""
from collections import Counter
from datetime import datetime,timezone
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
from urllib.request import build_opener
from urllib.parse import urlencode

from build_combined import require
from scripts import water_admission as gate

projection = gate.projection
history = gate.history
w = projection.w
p = history.prop
ORIGIN = 'https://jeremyhennessy.github.io/FacilitySignal/'
CHARTS = w.cdc.CHARTS
CITY_RECORDS = ('FS-094','FS-095','FS-183','FS-185','FS-186')


def published():
    with build_opener(w.cdc.Fixed).open(ORIGIN+gate.PATH,timeout=60) as response:
        require(response.status==200 and response.geturl()==ORIGIN+gate.PATH,'release origin')
        return gate.validate(response.read(gate.FILE['bytes']+1))


def compare(previous,current):
    # Row IDs can be replaced wholesale at refresh. Compare each reported field and multiplicity by physical key.
    before,after=Counter(previous),Counter(current)
    removed=before-after
    added=after-before
    return dict(prior_rows=before.total(),current_rows=after.total(),unchanged=(before&after).total(),
                previously_only=removed.total(),currently_only=added.total(),
                affected_keys=len({k for k,fields in removed.keys()|added.keys()}))


def prior_rows(doc,source):
    if source=='FS-189':
        for key,rows in doc['parcels'].items():
            for r in rows:
                yield key,tuple(r[1:])
        return
    for key,group in doc['properties'].items():
        for r in group.get(source,[]):
            yield key,tuple(r[1:])


def property_rows(doc,source,rule,view):
    groups=doc['properties']
    keys=sorted(groups)
    verified={k.split('/')[0]:k for k,g in groups.items() if g.get('FS-188')}
    numeric=next(f['dataTypeName'] for f in rule['fields'] if f['fieldName']=='bin')=='number' if source in CITY_RECORDS else None
    seen=set()
    for chunk in p.groups(source,keys):
        for offset in range(0,30000,p.PAGE):
            if source in CITY_RECORDS:
                keylist=','.join(chunk if numeric else ["'"+k+"'" for k in chunk])
                path=w.soql.query(source,rule['selected'],offset,p.PAGE)+'&'+urlencode({'$where':'bin in ('+keylist+')'})
                raw=w.city.download(path,p.LIMIT)
                rows=w.check_rows(source,raw,rule['selected'],len(w.decode(raw)),seen)
                require(len(rows)<=p.PAGE,'page size')
            else:
                raw=w.city.download(p.nyc.query(source,chunk,offset,p.PAGE),p.LIMIT)
                rows=p.check(source,raw,chunk,seen)
            for r in rows:
                if source in CITY_RECORDS:
                    key=w.property_key(r,source)
                    require(p.key_value(r['bin']) in chunk,'building filter drift')
                    if key not in groups:
                        continue
                    fields=projection.HEADERS[source]
                else:
                    identifier=p.key_value(r[p.nyc.KEY[source]])
                    key=identifier if source=='FS-189' else verified.get(identifier)
                    if not key or (source=='FS-189' and key not in doc['parcels']):
                        continue
                    fields=history.HEADERS[source]
                    if source in ('FS-188','FS-190','FS-192','FS-193'):
                        k={'FS-188':'base_bbl','FS-190':'nyc_borough_block_and_lot','FS-192':'bbl','FS-193':'gis_bbl'}[source]
                        if p.key_value(r.get(k))!=key.split('/')[1]:
                            continue
                    if source=='FS-190' and (p.key_value(r.get('number_of_buildings'))!='1'
                            or not re.fullmatch(r'20[0-9]{2}',r.get('report_year',''))):
                        continue
                yield key,tuple(projection.clean(r.get(field)) for field in fields)
            if len(rows)<p.PAGE:
                break
        else:
            raise ValueError('publisher scope exceeds reviewed pagination')
    after=(w.city if source in CITY_RECORDS else p.nyc).describe(source)
    require(all(after[k]==v for k,v in view.items() if k!='metadata_sha256'),'edition changed during review')


def industrial_changes(previous,current):
    """Compare the same building/lot, request and application. Never export identifiers or values."""
    headers=projection.HEADERS['FS-185']
    require(headers[:2]==['requestid','applicationid'],'permit identity columns')
    def index(rows):
        indexed={}
        for pair,fields in rows:
            key=(pair,*fields[:2])
            require(len(fields)==len(headers) and all(key) and key not in indexed,
                    'unresolved industrial permit identity')
            indexed[key]=fields
        return indexed
    before,after=index(previous),index(current)
    shared=before.keys()&after.keys()
    changes=Counter(field for key in shared
                    for field,x,y in zip(headers,before[key],after[key],strict=True) if x!=y)
    return dict(matched_keys=len(shared),missing_keys=len(before.keys()-shared),new_keys=len(after.keys()-shared),
                changed_rows=sum(before[k]!=after[k] for k in shared),changed_fields=dict(changes),
                retained_fields_sha256=hashlib.sha256(w.encode(sorted(current))).hexdigest())


GROUP_FIELDS = {
    'FS-094': ['system_id'], 'FS-095': ['system_id'],
    'FS-183': ['activity_type', 'activity_year'], 'FS-186': [],
    'FS-188': [], 'FS-189': [], 'FS-190': ['property_id', 'report_year'],
    'FS-191': [], 'FS-192': ['job_filing_number', 'sequence_number'],
    'FS-193': ['job_filing_number'],
}


def field_differences(source, previous, current):
    """Only compare field distributions for unchanged group sizes. Do not pair individual events."""
    keys = GROUP_FIELDS[source]
    fields = list((projection if source in CITY_RECORDS else history).HEADERS[source])
    require(fields[:len(keys)] == keys, 'comparison columns')

    def groups(rows):
        index = {}
        held = 0
        for pair, values in rows:
            require(len(values)==len(fields), 'comparison width')
            key = (pair,*values[:len(keys)])
            if not all(key):
                held += 1
                continue
            index.setdefault(key,[]).append(values)
        return index,held

    old,old_held = groups(previous)
    new,new_held = groups(current)
    shared = old.keys() & new.keys()
    resized = sum(len(old[k])!=len(new[k]) for k in shared)
    affected = repeated = association_only = 0
    changed = Counter()
    for k in shared:
        left,right = old[k],new[k]
        if len(left)!=len(right) or Counter(left)==Counter(right):
            continue
        affected += 1
        repeated += int(len(left)>1)
        differing = [field for i,field in enumerate(fields)
                     if Counter(row[i] for row in left)!=Counter(row[i] for row in right)]
        changed.update(differing)
        association_only += int(not differing)
    return dict(group_by=['tax_lot' if source=='FS-189' else 'building_and_lot',*keys], shared_groups=len(shared), resized_groups=resized,
                previous_only_groups=len(old.keys()-shared), current_only_groups=len(new.keys()-shared),
                missing_key_rows_before=old_held, missing_key_rows_after=new_held,
                changed_equal_size_groups=affected, changed_multirow_groups=repeated,
                changed_combinations_only=association_only, differing_groups_by_field=dict(changed),
                scope='Equal-size groups only. Counts can overlap across fields. No event or device matching.')


def city_status(source,definition,doc):
    if source in w.city.SOURCES:
        view=w.city.describe(source)
        w.metadata(source,view,definition)
        baseline=definition['rowsUpdatedAt']
    else:
        view=p.nyc.describe(source)
        if source=='FS-190' and os.environ.get('GITHUB_EVENT_NAME')=='pull_request':
            for key, expected in definition['agency'].items():
                if view.get(key)!=expected:
                    print('FS-190 changed publisher metadata:',key)
                    if key in ('name','description','attribution','licenseId','publisher_notes','publicationDate','attachments'):
                        print('FS-190 metadata JSON:',json.dumps(view.get(key),sort_keys=True,ensure_ascii=True)[:4000])
            print('FS-190 revision:',view.get('rowsUpdatedAt'))
            print('FS-190 fields match:',[v for v in view['fields'] if v['fieldName'] in definition['selected']]==definition['fields'])
        p.verify_view(source,view,definition)
        baseline=definition['reviewed_at']
    if doc:
        baseline=int(datetime.fromisoformat(doc['sources'][source]['rows_updated_utc']).timestamp())
    latest=view['rowsUpdatedAt']
    require(latest>=baseline,'published revision moved backwards')
    result=dict(status='publisher_update' if latest>baseline else 'same_update_time',
                reviewed_epoch=baseline,observed_epoch=latest,dataset=view['dataset'])
    if source=='FS-184':
        path=w.soql.path(source,{'$select':'max(sampledatetime) as latest'})
        row,=w.decode(w.city.download(path,2048))
        observation=datetime.fromisoformat(row['latest'])
        result['last_observed']=observation.date().isoformat()
        result['later_closed_calendar_month_to_review']=(observation.year,observation.month)>(2026,10)
    if doc and latest>baseline and (source in CITY_RECORDS or source in history.HEADERS):
        previous,current=prior_rows(doc,source),property_rows(doc,source,definition,view)
        if source=='FS-185':
            previous,current=list(previous),list(current)
            result['request_changes']=industrial_changes(previous,current)
        if source in GROUP_FIELDS:
            previous,current=list(previous),list(current)
            result['group_review']=field_differences(source,previous,current)
        result['row_changes']=compare(previous,current)
    return result


def rates():
    checks=[]
    for key,(chart,chart_hash,filename,digest) in CHARTS.items():
        for kind,root,name,pin in (('chart',w.cdc.URL,chart,chart_hash),('table',w.cdc.ROOT,filename,digest)):
            url=root+name
            check=dict(series=key,asset=kind)
            try:
                with build_opener(w.cdc.Fixed).open(url,timeout=45) as resp:
                    require(resp.status==200 and resp.geturl()==url,'bounded CDC change origin')
                    raw=resp.read(1000001)
                    require(0<len(raw)<=1000000,'bounded CDC change review')
                check['status']='same_pinned_bytes' if hashlib.sha256(raw).hexdigest()==pin else 'publisher_update'
            except (HTTPException,OSError,ValueError) as exc:
                check.update(status='unverified',reason=type(exc).__name__,http=getattr(exc,'code',None))
            checks.append(check)
    counts=Counter(check['status'] for check in checks)
    status=('unverified' if not checks or counts['unverified'] else
            'publisher_update' if counts['publisher_update'] else 'same_pinned_bytes')
    return dict(status=status,tables=len(CHARTS),charts=len(CHARTS),assets=checks,
                changed_assets=counts['publisher_update'],unverified_assets=counts['unverified'])

def review_failure(exc):
    # Do not put publisher responses, URLs, credentials or field values in the artifact.
    allowed = {'publisher identity and edition', 'publisher use changes', 'published field meanings',
               'comparison columns', 'comparison width', 'edition changed during review',
               'publisher scope exceeds reviewed pagination', 'page bound',
               'publisher row key, boundary or identity', 'published revision moved backwards',
               'unexpected identifying content', 'building filter drift', 'page size'}
    frame = exc.__traceback__
    site = 'publisher'
    while frame:
        fn = frame.tb_frame.f_code
        if fn.co_name in ('city_status','property_rows','verify_view','describe','field_differences',
                          'check','query','download','clean','compare','industrial_changes'):
            site = fn.co_name + ':' + str(frame.tb_lineno)
        frame = frame.tb_next
    return dict(status='unverified',reason=type(exc).__name__,http=getattr(exc,'code',None),
                stage=site, check=str(exc) if str(exc) in allowed else 'unclassified')


def run(output,contract_only=False):
    require('AZURE_STORAGE_KEY' not in os.environ,'no storage credentials')
    gate.policy()
    doc=None if contract_only else published()
    catalog={**w.scope(),**p.scope()['datasets']}
    observations={}
    for source in [*catalog,'FS-187']:
        try:
            obs=rates() if source=='FS-187' else city_status(source,catalog[source],doc)
        except Exception as exc:
            obs=review_failure(exc)
        observations[source]=obs
        if obs['status'] in ('unverified','publisher_update') or obs.get('later_closed_calendar_month_to_review'):
            print('::warning::'+source+' requires edition review. Keep the last approved public evidence.')
    result=dict(edition=None if contract_only else gate.DIGEST,
                reference='reviewed source contracts' if contract_only else 'verified public derivative',
                checked=datetime.now(timezone.utc).isoformat(),sources=observations,
                raw_rows=0,publication=False,azure_writes=0,
                limits='Metadata dates alone do not establish content equality. Compare eligible records at prior '
                       'building and parcel keys only when the publisher update time advances. A changed value may '
                       'appear on both sides. Recheck identity, corrections and coverage before any update.')
    with output.open('x') as f:
        json.dump(result,f,sort_keys=True,indent=2)
    require(len(observations)==14 and all(x['status']!='unverified' for x in observations.values()),'review held')


if __name__=='__main__':
    run(Path(os.environ['RUNNER_TEMP'])/'building-changes.json',os.environ['GITHUB_EVENT_NAME']=='pull_request')
