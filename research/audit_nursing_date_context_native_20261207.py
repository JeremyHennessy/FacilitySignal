"""Independent exact sealed date-context oracle. No network or runtime writes."""
import collections, datetime, hashlib, json, pathlib, tarfile, zipfile, sys
ROOT=pathlib.Path(__file__).resolve().parent
ZIP_SHA='7a83a3aebfede2cea3e0055433e9cc93a95522aa082ca9f9ac7031e4a3b60e14'
MANIFEST_SHA='509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948'
DIRECTORY_SHA='36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce'
AXES=[('survey_dates','survey_date'),('health_citations','survey_date'),('fire_citations','survey_date'),('survey_summary','health_survey_date'),('survey_summary','fire_survey_date'),('penalties','penalty_date')]
PREFIX='web/cms-nursing-regulatory/'
def sha(b):return hashlib.sha256(b).hexdigest()
def date(v):
    try:return isinstance(v,str) and datetime.date.fromisoformat(v).isoformat()==v
    except ValueError:return False
def audit(archive,stage):
    with archive.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==ZIP_SHA
    files={}
    with zipfile.ZipFile(archive) as z, z.open('artifact.tar') as raw, tarfile.open(fileobj=raw,mode='r|') as t:
        for m in t:
            n=m.name.removeprefix('./')
            if m.isfile() and (n.startswith(PREFIX) or n in ('web/public-directory/nursing.json','product/product.js')):
                assert n not in files;files[n]=t.extractfile(m).read()
    assert sha(files[PREFIX+'manifest.json'])==MANIFEST_SHA and sha(files['web/public-directory/nursing.json'])==DIRECTORY_SHA
    manifest=json.loads(files[PREFIX+'manifest.json']);directory={(r['state'],r['ccn']) for r in json.loads(files['web/public-directory/nursing.json'])['records']}
    assert manifest['directory_sha256']==DIRECTORY_SHA and manifest['release']=='2026-10-28' and len(directory)==14686 and len(manifest['shards'])==415
    assert {n for n in files if n.startswith(PREFIX)}=={PREFIX+'manifest.json'}|{PREFIX+'shards/'+k+'.json' for k in manifest['shards']}
    seen=set();totals=collections.Counter();summary={f+':'+k:collections.Counter() for f,k in AXES};digest=hashlib.sha256();fixture={};groups=0
    with (stage/'records.ndjson').open('w') as out:
        for bucket,pin in sorted(manifest['shards'].items()):
            raw=files[PREFIX+'shards/'+bucket+'.json'];assert len(raw)==pin['bytes'] and sha(raw)==pin['sha256'];shard=json.loads(raw);assert shard['bucket']==bucket and shard['release']==manifest['release'] and len(shard['records'])==pin['providers'];st=bucket.split('-')[0];counts=collections.Counter()
            for ccn,record in sorted(shard['records'].items()):
                key=(st,ccn);assert key in directory and key not in seen and bucket==st+'-'+str(sum(map(ord,ccn))%8);seen.add(key);assert set(record)==set(manifest['sources'])
                for f,rs in record.items():
                    assert all(len(r)==len(manifest['sources'][f]['fields']) for r in rs);counts[f]+=len(rs)
                by=collections.defaultdict(lambda:collections.defaultdict(list));undated=collections.defaultdict(list)
                for family,field in AXES:
                    name=family+':'+field;index=manifest['sources'][family]['fields'].index(field)
                    for pos,row in enumerate(record[family],1):
                        v=row[index];target=by[v] if date(v) else undated;target[name].append(pos);summary[name]['valid' if date(v) else 'undated']+=1
                dates=sorted(by,reverse=True);groups+=len(dates)
                def entries(mapping):return [[f+':'+field,mapping.get(f+':'+field,[])] for f,field in AXES]
                expected=[st,ccn,[[d,entries(by[d])] for d in dates],entries(undated)]
                digest.update((json.dumps(expected,separators=(',',':'))+'\n').encode());out.write(json.dumps([st,ccn,record],separators=(',',':'))+'\n')
                if key==('DC','095014'):fixture={'state':st,'ccn':ccn,'dates':len(dates),'most_recent_date':dates[0] if dates else None,'most_recent_counts':{k:len(v) for k,v in entries(by[dates[0]])} if dates else {},'undated_counts':{k:len(v) for k,v in entries(undated)}}
            assert dict(counts)==pin['rows'];totals.update(counts)
    assert seen==directory and totals==collections.Counter({k:v['source_rows'] for k,v in manifest['sources'].items()})
    for family,field in AXES:assert sum(summary[family+':'+field].values())==totals[family]
    (stage/'original.js').write_bytes(files['product/product.js'])
    return {'status':'PASS_INDEPENDENT_DATE_CONTEXT_ORACLE','sealed_artifact_id':16097544348,'sealed_zip_sha256':ZIP_SHA,'manifest_sha256':MANIFEST_SHA,'directory_sha256':DIRECTORY_SHA,'shards':415,'providers':len(seen),'source_rows':dict(totals),'date_axes':summary,'provider_date_groups':groups,'position_oracle_sha256':digest.hexdigest(),'fixture':fixture,'scope':'Literal projected date references only; summary rows contribute two separate field references, not unique inspections or asserted event joins.'}
if __name__=='__main__':
    stage=pathlib.Path(sys.argv[2]);stage.mkdir(parents=True,exist_ok=True);result=audit(pathlib.Path(sys.argv[1]),stage);(stage/'oracle.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(json.dumps(result,indent=2,sort_keys=True))
