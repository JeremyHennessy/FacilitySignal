"""FS-184 private source edition. Replay exact DEP pages after write and on a fresh runner."""
from contextlib import closing
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import azure_national_archive as archive
from build_combined import require, sha
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts import nyc_distribution_history as source

KEY = 'nyc-distribution-water-history'
WORKFLOW = 'JeremyHennessy/FacilitySignal/.github/workflows/nyc-distribution-history.yml@refs/heads/main'
POLICY = source.water.ROOT/'research/nyc_distribution_history_20261215.json'
POLICY_SHA = '16a20303f6786ed157f3a2c500c45a03bc54577288b15ff7aaa0f09ed201d468'


def approved():
    require(not POLICY.is_symlink() and sha(POLICY)==POLICY_SHA, 'sealed source decision')
    policy = source.water.decode(POLICY.read_bytes())
    require(policy['prior_contract']==source.water.PIN and policy['dataset']=='bkwf-xfky' and
            policy['source']=='FS-184' and policy['public_promotion'] is False and
            policy['fields']==list(source.FIELDS) and sorted(policy['monthly'])==list(source.MONTHS)
            and policy['monthly'].get(source.END) is None, 'water field and time scope')
    return policy


def check(db, capture):
    rule = approved()
    identity,summary = source.replay(db,capture)
    require(source.fingerprint(identity)==rule['source_sha256'] and
            source.fingerprint(summary)==rule['summary_sha256'] and
            summary['monthly']==rule['monthly'] and summary['observations']==rule['observations'],
            'unexpected water edition or field totals')
    return dict(source=source.ID,sha256=rule['source_sha256'],identity=identity,capture=capture,
                authority=POLICY_SHA,attribution=capture['metadata']['attribution']),summary


class Reader(storage.SourceAzure):
    def create(self,*args,**kwargs):
        raise ValueError('read only')


def restore(store, folder, receipt):
    digest = approved()['source_sha256']
    rec = storage.existing(store,KEY,digest)
    require(rec is not None and rec['public_promotion'] is False,'private completion')
    name = storage.prefix_for(KEY,digest)+'/complete.json'
    original,pin,head = ext.read_small(store,name,receipt)
    require(rec==original,'unchanged receipt')
    for f in rec['files']:
        ext.fetch_verified(store,rec['payload_prefix']+'/'+f['path'],f,folder/f['path'])
    audit = source.water.decode((folder/'audit.json').read_bytes())
    db = folder/'projection.sqlite3'
    publisher,summary = check(db,rec['publisher']['capture'])
    require(audit['publisher']==publisher==rec['publisher'] and audit['summary']==summary==rec['summary']
            and audit['projection_sha256']==sha(db) and audit['projection_bytes']==db.stat().st_size
            and audit['public_promotion'] is False,'independent historical replay')
    require(ext.read_small(store,name,pin)[2]==head,'receipt drift')
    return pin,summary


def main(env):
    run,commit = archive.run_key(env)
    job = env['GITHUB_JOB']
    require(env['GITHUB_EVENT_NAME']=='push' and env['GITHUB_WORKFLOW_REF']==WORKFLOW
            and job in ('deliver','readback') and env['GITHUB_RUN_ATTEMPT']=='1','trusted first attempt')
    os.umask(0o077)
    root = Path(env['RUNNER_TEMP']).resolve()
    require(not root.is_relative_to(source.water.ROOT),'isolated temporary tree')
    digest = approved()['source_sha256']
    db = root/'history.sqlite3'
    metadata = root/'history-capture.json'
    stage = env.get('WATER_STAGE')
    if stage=='inventory':
        require(job=='deliver','read before acquisition')
        with closing(Reader(env)) as store:
            national = ext.national_manifest(store)
            present = storage.existing(store,KEY,digest) is not None
            ext.unchanged(store,national)
        with Path(env['GITHUB_OUTPUT']).open('a') as f:
            print('acquire='+('no' if present else 'yes'),file=f)
        return
    if stage=='collect':
        require(job=='deliver' and 'AZURE_STORAGE_KEY' not in env,'credential-free publisher read')
        capture = source.collect(db)
        check(db,capture)
        with metadata.open('xb') as f:
            f.write(source.water.encode(capture))
        return
    require(stage=='verify','unknown operation')
    readback = job=='readback'
    expected = env['RECEIPT'] if readback else None
    created = False
    with closing((Reader if readback else storage.SourceAzure)(env)) as store, TemporaryDirectory(dir=root) as tmp:
        national = ext.national_manifest(store)
        if not readback and storage.existing(store,KEY,digest) is None:
            require(db.is_file() and not db.is_symlink() and 0<db.stat().st_size<=storage.MAX_DB and
                    metadata.is_file() and not metadata.is_symlink() and 0<metadata.stat().st_size<=2_000_000,
                    'qualified inputs only')
            publisher,summary = check(db,source.water.decode(metadata.read_bytes()))
            audit = dict(publisher=publisher,summary=summary,projection_sha256=sha(db),
                         projection_bytes=db.stat().st_size,public_promotion=False,reuse_review='pending')
            storage.publish(store,KEY,publisher,db,audit,Path(tmp),national)
            created = True
        replay = Path(tmp)/'restore'
        replay.mkdir()
        pin,summary = restore(store,replay,expected)
        ext.unchanged(store,national)
        store.private()
    if not readback:
        with Path(env['GITHUB_OUTPUT']).open('a') as f:
            print('receipt='+pin,file=f)
    proof = dict(job=job,run=run,commit=commit,source_sha256=digest,receipt_sha256=pin,created=created,
                 verified=True,checksummed_files=2,summary=summary)
    with (root/'distribution-replay.json').open('xb') as f:
        f.write(archive.encode(proof))


if __name__=='__main__':
    main(os.environ)
