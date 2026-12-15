"""FS-195. CDC waterborne outbreak history. Create only, no public serving."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

import azure_national_archive as archive
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts import cdc_water_outbreaks as source

ROOT = Path(__file__).resolve().parents[1]

KEY = 'cdc-nors-waterborne-reports'
WORKFLOW = 'JeremyHennessy/FacilitySignal/.github/workflows/cdc-water-outbreaks.yml@refs/heads/main'
RULE = 'e233a258a8e0bacf093ecc5eb7c34d3ba81f1e8e8595d4e291758aa6ad494abf'
COLUMNS = ('ordinal',*source.COLUMNS)


def policy():
    path = ROOT/'research/cdc_water_outbreaks_20261215.json'
    require(not path.is_symlink() and sha(path)==RULE,'reviewed CDC extract')
    doc = json.loads(path.read_bytes())
    require(doc['dataset']==source.ID and doc['source_url']==source.URL and
            doc['source_revision']==source.REV and doc['license']=='USGOV_WORKS','edition')
    return doc


def identity():
    doc = policy()
    return dict(rows_updated=source.REV,selected_response_sha256=doc['response_sha256'],
                retained_sha256=doc['retained_sha256'],dataset=source.ID,columns=list(source.COLUMNS),url=source.URL)


def identity_hash():
    return source.digest(archive.encode(identity()))


def metadata(time):
    return dict(source='FS-195',attribution=source.PUBLISHER,identity=identity(),rule=RULE,
                dictionary=policy()['dictionary'],retrieved_at=time,sha256=identity_hash())


def summarize(records):
    d = policy()
    raw = json.dumps(records,ensure_ascii=True,separators=(',',':')).encode()
    require(source.digest(raw)==d['retained_sha256'],'CDC rows')
    summary = source.summarize(records)
    require(source.digest(archive.encode(summary))==d['summary_sha256'],'public counts drift')
    return summary


def acquire():
    d = policy()
    rows,source_info = source.acquire()
    require(source_info['dictionary']==d['dictionary'] and source_info['selected_response_sha256']==d['response_sha256']
            and source_info['retained_sha256']==d['retained_sha256'],'source, dictionary or content changed')
    return dict(publisher=metadata(source_info['retrieved_at']),rows=rows)


def write_db(path, records):
    with closing(sqlite3.connect(path)) as db:
        db.execute('CREATE TABLE outbreaks(ordinal TEXT PRIMARY KEY,'+','.join(k+' TEXT' for k in COLUMNS[1:])+')')
        db.executemany('INSERT INTO outbreaks VALUES('+','.join('?' for k in COLUMNS)+')',records)
        db.commit()
        check_integrity(db)


def restore(store, folder, digest, receipt):
    require(digest==identity_hash(),'frozen CDC edition')
    rec = storage.existing(store,KEY,digest)
    require(rec is not None and not rec['public_promotion'],'qualified CDC edition')
    name = storage.prefix_for(KEY,digest)+'/complete.json'
    before,pin,head = ext.read_small(store,name,receipt)
    require(rec==before and rec['publisher']==metadata(rec['publisher']['retrieved_at']) and
            source.digest(archive.encode(rec['publisher']['identity']))==digest, 'receipt identity')
    for f in rec['files']:
        ext.fetch_verified(store,rec['payload_prefix']+'/'+f['path'],f,folder/f['path'])
    audit = json.loads((folder/'audit.json').read_bytes())
    path = folder/'projection.sqlite3'
    with closing(readonly(path)) as db:
        check_integrity(db)
        require(tuple(r[1] for r in db.execute('PRAGMA table_info(outbreaks)'))==COLUMNS, 'schema drift')
        result = db.execute('SELECT * FROM outbreaks ORDER BY CAST(ordinal AS INTEGER)').fetchall()
        require(summarize(result)==audit['summary']==rec['summary'] and sha(path)==audit['projection_sha256']
                and audit['publisher']==rec['publisher'],'CDC history proof')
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
    path = root/'nors-input.json'
    if job=='deliver' and env.get('COLLECT_WATERBORNE')=='1':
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
        require(publisher==metadata(publisher['retrieved_at']) and digest==identity_hash(),'source digest')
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
    with (root/'nors-counts.json').open('xb') as out:
        out.write(archive.encode(proof))


if __name__=='__main__':
    main(os.environ)
