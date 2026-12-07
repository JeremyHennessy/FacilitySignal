"""Read-only date-context audit of the exact #604 sealed public runtime.
No row exports, source acquisition, storage writes or survey/event identity inference.
Usage: python audit_nursing_regulatory_date_context_20261207.py SEALED_ZIP --out RECEIPT
"""
import argparse, collections, datetime, hashlib, json, tarfile, zipfile
from pathlib import Path

ZIP_PIN='77e51baa96ac1cdca40a81cbd53b5cbb069bc3d7cf2aa4940d25a402594f9e4d'
MARKER_PIN='385ddc2a1b29ffb5314ed176659f05d9bae07ed5f321e49c13a10dbc74e99315'
SOURCE_COMMIT='cca912cb1a94412969f9fb913b1af05f529c698a'
PREFIX='web/cms-nursing-regulatory/'
FAMILIES={'health_citations':('health_survey_date', {'Health Standard','Health Complaint','Infection Control'}), 'fire_citations':('fire_survey_date', {'Fire Safety Standard','Fire Safety Complaint'})}

def sha(raw): return hashlib.sha256(raw).hexdigest()
def require(ok, msg):
    if not ok: raise ValueError(msg)
def date_ok(v):
    if not isinstance(v,str): return False
    try: return datetime.date.fromisoformat(v).isoformat()==v
    except ValueError: return False

def audit(path):
    with path.open('rb') as f: require(hashlib.file_digest(f,'sha256').hexdigest()==ZIP_PIN,'sealed ZIP pin')
    wanted={}
    with zipfile.ZipFile(path) as z, z.open('artifact.tar') as raw, tarfile.open(fileobj=raw,mode='r|') as t:
        for m in t:
            name=m.name.removeprefix('./')
            if m.isfile() and (name.startswith(PREFIX) or name in ('regulatory-delivery.json','web/public-directory/nursing.json')):
                require(name not in wanted,'duplicate path'); wanted[name]=t.extractfile(m).read()
    marker=wanted['regulatory-delivery.json']; require(sha(marker)==MARKER_PIN,'marker pin')
    require(json.loads(marker)['source_commit']==SOURCE_COMMIT,'source commit')
    manifest_raw=wanted[PREFIX+'manifest.json']; manifest=json.loads(manifest_raw)
    directory_raw=wanted['web/public-directory/nursing.json']; require(sha(directory_raw)==manifest['directory_sha256'],'directory pin')
    directory={(x['state'],x['ccn']) for x in json.loads(directory_raw)['records']}
    require(len(directory)==manifest['provider_records']==14686,'directory population')
    fields={k:{f:i for i,f in enumerate(s['fields'])} for k,s in manifest['sources'].items()}
    rows=collections.Counter(); seen=set(); date_ord=set(); summary_ord=set(); penalty_ord=set()
    finding_context={k:collections.Counter() for k in FAMILIES}; summary_context={k:collections.Counter() for k in FAMILIES}; survey_types=collections.Counter()
    for bucket,pin in manifest['shards'].items():
        blob=wanted[PREFIX+'shards/'+bucket+'.json']; require(len(blob)==pin['bytes'] and sha(blob)==pin['sha256'],'shard pin '+bucket)
        shard=json.loads(blob); require(shard['bucket']==bucket and shard['release']==manifest['release'],'shard identity')
        state=bucket.split('-')[0]
        for ccn,record in shard['records'].items():
            key=(state,ccn); require(key in directory and key not in seen and bucket==state+'-'+str(sum(map(ord,ccn))%8),'provider/bucket identity'); seen.add(key)
            require(set(record)==set(fields),'family inventory')
            for family,values in record.items():
                rows[family]+=len(values); require(all(len(v)==len(fields[family]) for v in values),'row width')
            sv=fields['survey_dates']; su=fields['survey_summary']; pe=fields['penalties']
            dates=collections.defaultdict(list)
            for row in record['survey_dates']:
                ordinal=row[sv['source_ordinal']]; require(ordinal not in date_ord,'duplicate survey ordinal'); date_ord.add(ordinal)
                survey_types[row[sv['survey_type']]]+=1
                if date_ok(row[sv['survey_date']]): dates[row[sv['survey_date']]].append(row)
            for row in record['penalties']:
                ordinal=row[pe['source_ordinal']]; require(ordinal not in penalty_ord,'duplicate penalty ordinal'); penalty_ord.add(ordinal)
            for row in record['survey_summary']:
                ordinal=row[su['source_ordinal']]; require(ordinal not in summary_ord,'duplicate summary ordinal'); summary_ord.add(ordinal)
            for family,(summary_date,types) in FAMILIES.items():
                fc=finding_context[family]; sc=summary_context[family]; f=fields[family]
                findings=collections.Counter(row[f['survey_date']] for row in record[family] if date_ok(row[f['survey_date']]))
                fc['finding_rows_invalid_or_missing_date']+=len(record[family])-sum(findings.values())
                summary_dates=collections.Counter(row[su[summary_date]] for row in record['survey_summary'] if date_ok(row[su[summary_date]]))
                for date,count in findings.items():
                    fc['provider_date_groups']+=1; fc['finding_rows_valid_date']+=count
                    candidates=[r for r in dates[date] if r[sv['survey_type']] in types]
                    label=('none' if not candidates else 'one' if len(candidates)==1 else 'multiple')
                    fc['survey_date_candidate_'+label+'_groups']+=1; fc['survey_date_candidate_'+label+'_finding_rows']+=count
                    if not candidates and dates[date]: fc['other_survey_type_same_date_groups']+=1
                    label=('none' if summary_dates[date]==0 else 'one' if summary_dates[date]==1 else 'multiple')
                    fc['summary_date_candidate_'+label+'_groups']+=1; fc['summary_date_candidate_'+label+'_finding_rows']+=count
                for row in record['survey_summary']:
                    sc['summary_rows']+=1; date=row[su[summary_date]]
                    if not date_ok(date): sc['invalid_or_missing_date']+=1; continue
                    sc['valid_date']+=1
                    standard='Health Standard' if family=='health_citations' else 'Fire Safety Standard'
                    candidates=[r for r in dates[date] if r[sv['survey_type']]==standard and r[sv['cycle']]==row[su['cycle']]]
                    label=('none' if not candidates else 'one' if len(candidates)==1 else 'multiple')
                    sc['same_literal_date_cycle_standard_'+label]+=1
                    if findings[date]: sc['has_same_date_finding_rows']+=1
    require(seen==directory,'provider coverage'); require(rows==collections.Counter({k:s['source_rows'] for k,s in manifest['sources'].items()}),'family row totals')
    require(len(date_ord)==rows['survey_dates'] and len(summary_ord)==rows['survey_summary'] and len(penalty_ord)==rows['penalties'],'source ordinal coverage')
    for k,c in finding_context.items():
        require(c['finding_rows_valid_date']+c['finding_rows_invalid_or_missing_date']==rows[k],'finding date partition')
        for context in ('survey_date','summary_date'):
            require(sum(c[context+'_candidate_'+label+'_groups'] for label in ('none','one','multiple'))==c['provider_date_groups'],'date group partition')
            require(sum(c[context+'_candidate_'+label+'_finding_rows'] for label in ('none','one','multiple'))==c['finding_rows_valid_date'],'date row partition')
    for c in summary_context.values():
        require(c['valid_date']+c['invalid_or_missing_date']==c['summary_rows']==rows['survey_summary'],'summary date partition')
        require(sum(c['same_literal_date_cycle_standard_'+x] for x in ('none','one','multiple'))==c['valid_date'],'summary context partition')
    return {'status':'PASS_DATE_CONTEXT_ONLY','sealed_artifact_id':16066700766,'sealed_zip_sha256':ZIP_PIN,'deployed_commit':SOURCE_COMMIT,'marker_sha256':MARKER_PIN,'manifest_sha256':sha(manifest_raw),'release':manifest['release'],'provider_records':len(seen),'verified_shards':len(manifest['shards']),'source_rows':dict(rows),'source_linkage':{k:v['linkage'] for k,v in manifest['sources'].items()},'survey_date_source_types':dict(survey_types),'finding_context':finding_context,'summary_context':summary_context,'scope':'literal projected provider/date context only; survey dates CCN-only directory candidate, summary prior same-state check with raw state not retained; zero asserted cross-source event links; no claim of unique inspection, compliance, correction or missing raw field recovery','types_for_context':{k:sorted(v[1]) for k,v in FAMILIES.items()},'public_admission_change':False,'azure_writes':False}

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('archive',type=Path); p.add_argument('--out',type=Path,required=True); a=p.parse_args()
    result=audit(a.archive); a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8'); print(json.dumps(result,indent=2,sort_keys=True))
