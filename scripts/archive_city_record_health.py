"""FS-194. NYC Health + Hospitals notices by City Record key. Create only, no public serving."""
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory

import azure_national_archive as archive
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts import city_record_health as source

ROOT = Path(__file__).resolve().parents[1]
KEY = 'nyc-health-hospitals-procurement'
WORKFLOW = 'JeremyHennessy/FacilitySignal/.github/workflows/city-record-health.yml@refs/heads/main'
RULE = 'd6eac55ac7f81dec7614c385b239993d08bd45777f1f1593be9eb446bae9f5b1'
COLUMNS = ('request_id','start_date','end_date','type_of_notice_description','category_description',
           'selection_method_description','due_date','contract_amount','title_sha256','features')
SELECT = (*COLUMNS[:-2], 'short_title','agency_name','section_name')
SCOPE = "agency_name='NYC Health + Hospitals' AND section_name='Procurement'"
DEADLINES = {'20260309026':'2026-05-07T13:30:00.000','20260618001':'2026-08-27T11:00:00.000',
             '20260624027':'2026-10-15T11:00:00.000'}
TERMS = {
    'cooling_tower':r'\bcooling[ -]+towers?\b',
    'water':r'\b(water|plumbing|backflow|wastewater|legionella|legionnaires)\b',
    'ventilation':r'\b(air[ -]?condition(?:ing|ers?)|hvac|ventilation|chillers?|air handl(?:ers?|ing))\b',
    'boiler':r'\b(boilers?|pressure vessels?|steam)\b',
    'electrical':r'\b(electrical|generators?|switchgear|transformers?)\b',
    'elevator':r'\b(elevators?|escalators?)\b',
    'fire':r'\b(fire|sprinklers?)\b',
    'medical_gas':r'\b(medical gas(?:es)?|medical oxygen)\b',
    'equipment':r'\b(medical equipment|imaging equipment|mri|ultrasound|ct scanners?)\b',
    'construction':r'\b(construction|renovations?|reconstruction|modernization|capital improvements?)\b',
    'environment':r'\b(asbestos|remediation|hazardous waste|emissions|energy efficiency)\b',
}


def policy():
    path = ROOT/'research/city_record_health_20261214.json'
    require(sha(path)==RULE and not path.is_symlink(),'city record dictionary')
    return json.loads(path.read_bytes())


def features(title):
    return ','.join(k for k,pattern in TERMS.items() if re.search(pattern,title,flags=re.I))


def rows(raw):
    for row in raw:
        require(set(row)<=set(SELECT) and row['agency_name']=='NYC Health + Hospitals'
                and row['section_name']=='Procurement','municipal scope')
        title = row.get('short_title','')
        require(isinstance(title,str) and len(title)<=10000, 'title scope')
        yield [row.get(k) for k in COLUMNS[:-2]] + [source.city.digest(title.encode()),features(title)]


def checked_view():
    d, v = policy()['view'], source.describe()
    require(all(d[k]==v[k] for k in ('dataset','source','fields','licenseId','name','attribution'))
            and v['licenseId']=='PUBLIC_DOMAIN' and v['rowsUpdatedAt']>=d['rowsUpdatedAt'], 'publisher definition drift')
    return v


def count():
    results,_ = source.query({'$select':'count(*) as n,count(distinct request_id) as unique_keys','$where':SCOPE})
    n = int(results[0]['n'])
    require(3<=n==int(results[0]['unique_keys'])<=12000,'notice identity count')
    return n


def acquire():
    start = checked_view()
    n = count()
    result, pins = [], []
    for offset in range(0,n,750):
        page,pin = source.query({'$select':','.join(SELECT),'$where':SCOPE,'$order':'request_id',
                                 '$offset':offset,'$limit':750})
        require(len(page)==min(n-offset,750),'short page')
        result.extend(rows(page))
        pins.append(pin)
    end = checked_view()
    require(start['rowsUpdatedAt']==end['rowsUpdatedAt'] and count()==n==len(result),'edition drift')
    identity = dict(dataset=source.ID,scope=SCOPE,columns=SELECT,order='request_id',page_size=750,
                    rows_updated=start['rowsUpdatedAt'],page_sha256=pins)
    meta = dict(source='FS-194',url=source.city.ORIGIN+'/resource/'+source.ID+'.json',identity=identity,
                sha256=source.city.digest(archive.encode(identity)),rule=RULE,metadata_sha256=start['metadata_sha256'],
                retrieved_at=datetime.now(timezone.utc).isoformat(),attribution=start['attribution'])
    return dict(publisher=meta, rows=result)


def summarize(records):
    witness = policy()['titles']
    types, annual, counts = Counter(), Counter(), Counter()
    dated = amount = previous = 0
    verified = {}
    for entry in records:
        require(len(entry)==len(COLUMNS) and all(x is None or type(x) is str and len(x)<=250 for x in entry),
                'notice schema')
        key, start, end, kind, category, method, due, value, title, topics = entry
        require(re.fullmatch(r'[0-9]{1,19}',key) and previous<int(key) and re.fullmatch('[0-9a-f]{64}',title),
                'ordered notice identifiers')
        previous = int(key)
        for literal in (start,end,due):
            if literal:
                datetime.fromisoformat(literal)
        dated += bool(due)
        if value is not None:
            require(Decimal(value).is_finite(),'reported amount')
            amount += 1
        require(not kind or re.fullmatch(r"[a-zA-Z0-9 &'()/.:-]{1,88}",kind),'notice type domain')
        types[kind or 'unreported'] += 1
        annual[start[:4] if start else 'unreported'] += 1
        tags = topics.split(',') if topics else []
        require(len(tags)==len(set(tags)) and set(tags)<=set(TERMS),'title markers')
        counts.update(tags)
        if key in witness:
            require(title==witness[key] and kind=='Solicitation' and due==DEADLINES[key] and
                start[:10]==('2026-03-16' if key=='20260309026' else '2026-06-26') and
                ('cooling_tower' in tags)==(key=='20260618001'),'Woodhull historical scope')
            verified[key]=due
    require(verified==DEADLINES and sum(types.values())==sum(annual.values())==len(records),'notice history')
    return dict(input_rows=len(records),retained_rows=len(records),reported_amounts=amount,reported_due_dates=dated,
                publication_years=dict(annual),notice_types=dict(types),title_markers=dict(counts),
                verified_notices=len(verified),confirmed_facility_assets=0,verified_awards_for_these_notices=0,
                public_promotion=False,limits=policy()['limits'])


def write_db(path, records):
    with closing(sqlite3.connect(path)) as db:
        db.execute('CREATE TABLE notices(request_id TEXT PRIMARY KEY,'+','.join(k+' TEXT' for k in COLUMNS[1:])+')')
        db.executemany('INSERT INTO notices VALUES('+','.join('?' for k in COLUMNS)+')',records)
        db.commit()
        check_integrity(db)


def restore(store, folder, digest, receipt):
    rec = storage.existing(store,KEY,digest)
    require(rec is not None and not rec['public_promotion'],'qualified city edition')
    name = storage.prefix_for(KEY,digest)+'/complete.json'
    before,pin,head = ext.read_small(store,name,receipt)
    require(rec==before and rec['publisher']['rule']==RULE and
            source.city.digest(archive.encode(rec['publisher']['identity']))==digest, 'receipt identity')
    for f in rec['files']:
        ext.fetch_verified(store,rec['payload_prefix']+'/'+f['path'],f,folder/f['path'])
    audit = json.loads((folder/'audit.json').read_bytes())
    path = folder/'projection.sqlite3'
    with closing(readonly(path)) as db:
        check_integrity(db)
        require(tuple(r[1] for r in db.execute('PRAGMA table_info(notices)'))==COLUMNS, 'schema drift')
        result = db.execute('SELECT * FROM notices ORDER BY CAST(request_id AS INTEGER)').fetchall()
        require(summarize(result)==audit['summary']==rec['summary'] and sha(path)==audit['projection_sha256']
                and audit['publisher']==rec['publisher'],'city history proof')
    require(ext.read_small(store,name,pin)[2]==head,'receipt drift')
    return rec, pin, result


class Reader(storage.SourceAzure):
    def create(self,*args,**kwargs):
        raise ValueError('read only')


def main(env):
    run, commit = archive.run_key(env)
    job = env['GITHUB_JOB']
    require(env.get('GITHUB_EVENT_NAME')=='push' and env.get('GITHUB_WORKFLOW_REF')==WORKFLOW and
            job in ('deliver','readback') and env['GITHUB_RUN_ATTEMPT']=='1','trusted main')
    os.umask(0o077)
    root = Path(env['RUNNER_TEMP']).resolve()
    require(not root.is_relative_to(ROOT),'isolated path')
    path = root/'city-record-input.json'
    if job=='deliver' and env.get('COLLECT_CITY_RECORD')=='1':
        require('AZURE_STORAGE_KEY' not in env,'no storage credentials')
        snapshot = acquire()
        summarize(snapshot['rows'])
        with path.open('xb') as f:
            f.write(archive.encode(snapshot))
        return
    created = False
    if job=='deliver':
        require(path.is_file() and not path.is_symlink() and path.stat().st_size<=16_000_000,'source file')
        snapshot = json.loads(path.read_bytes())
        publisher, records = snapshot['publisher'], snapshot['rows']
        summary = summarize(records)
        digest = publisher['sha256']
        require(source.city.digest(archive.encode(publisher['identity']))==digest,'source digest')
        expected = None
    else:
        digest, expected = env['SOURCE'], env['RECEIPT']
    cls = storage.SourceAzure if job=='deliver' else Reader
    with closing(cls(env)) as store, TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp)
        national = ext.national_manifest(store)
        if job=='deliver' and storage.existing(store,KEY,digest) is None:
            db = folder/'projection.sqlite3'
            write_db(db,records)
            audit = dict(summary=summary, publisher=publisher, projection_sha256=sha(db),
                         projection_bytes=db.stat().st_size, public_promotion=False, reuse_review='pending')
            storage.publish(store,KEY,publisher,db,audit,folder,national)
            created = True
        (folder/'replay').mkdir()
        rec, pin, result = restore(store,folder/'replay',digest,expected)
        if job=='deliver':
            require(records==list(map(list,result)), 'recovered rows')
        ext.unchanged(store,national)
        store.private()
    if job=='deliver':
        with Path(env['GITHUB_OUTPUT']).open('a') as out:
            print('source='+digest,file=out)
            print('receipt='+pin,file=out)
    proof = dict(verified=True,job=job,run=run,commit=commit,source_sha256=digest,receipt_sha256=pin,
                 created=created,checksummed_files=2,summary=rec['summary'],rows_updated=rec['publisher']['identity']['rows_updated'])
    with (root/'municipal-counts.json').open('xb') as out:
        out.write(archive.encode(proof))


if __name__=='__main__':
    main(os.environ)
