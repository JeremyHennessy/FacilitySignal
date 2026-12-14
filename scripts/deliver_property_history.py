"""Create-only private edition and reproducible links. No raw GitHub artifacts."""
from contextlib import closing
from hashlib import sha256
import io
import os
from pathlib import Path
import re

import azure_national_archive as archive
from build_combined import require
from scripts import institutional_property as prop
from scripts.azure_inventory import verify_inventory
from scripts.azure_verified_extension import read_small
from scripts.deliver_hospital_periods import Store as PairStore
from scripts.regulatory_blob_delivery import PREFIX

SOURCE = prop.SOURCE
LINKED = prop.LINKED
WORKFLOW = 'JeremyHennessy/FacilitySignal/.github/workflows/nyc-property-history.yml@refs/heads/main'


def trusted(env):
    run, commit = archive.run_key(env)
    require(env.get('GITHUB_EVENT_NAME')=='push' and env.get('GITHUB_WORKFLOW_REF')==WORKFLOW and
            env.get('GITHUB_JOB') in ('deliver','readback') and env.get('GITHUB_RUN_ATTEMPT')=='1',
            'trusted main only')
    return run,commit


class Store(PairStore):
    def bind(self, digest):
        require(re.fullmatch('[a-f0-9]{64}',digest) and not hasattr(self,'base'), 'one private edition')
        self.digest = digest
        self.base = PREFIX+'/'+digest
        self.payload = self.base+'/files'
        self.obj = self.payload+'/'+SOURCE
        self.reserved = self.payload+'/'+LINKED
        self.complete = self.base+'/complete.json'


def inspect(store):
    store.private()
    parts, heads, records = [], {}, []
    for path, name, cap in ((store.obj,SOURCE,65_000_000),(store.reserved,LINKED,32_000_000)):
        before = store.head(path)
        require(0<before['bytes']<=cap, 'size')
        raw = bytearray()
        for chunk in store.chunks(path,before['etag']):
            raw.extend(chunk)
            require(len(raw)<=before['bytes'], 'length')
        require(len(raw)==before['bytes'] and store.head(path)==before, 'stable bytes')
        heads[path] = before['etag']
        parts.append(bytes(raw))
        records.append(archive.bytes_record(name,raw))
    require(records[0]['sha256']==store.digest,'source archive hash')
    rebuilt, summary = prop.reconcile(parts[0],store.cohort)
    require(rebuilt==parts[1], 'independent source-to-property replay')
    verify_inventory(store,store.payload,records,heads)
    store.private()
    return dict(status='COMPLETE',format_version=1,domain='FACILITYSIGNAL_PRIVATE_NYC_BUILDING_HISTORY',
                files=records,heads=heads,payload_prefix=store.payload,policy=prop.PIN,summary=summary)


def verify(store, receipt=None):
    store.private()
    prior,digest,head = read_small(store,store.complete,receipt)
    proof = inspect(store)
    require(re.fullmatch('bootstrap-[0-9]+-1',prior['run']) and re.fullmatch('[a-f0-9]{40}',prior['commit'])
            and prior==dict(proof,run=prior['run'],commit=prior['commit'])
            and sha256(archive.encode(prior)).hexdigest()==digest and store.head(store.complete)==head,
            'immutable receipt')
    return dict(verified=True,source_sha256=store.digest,receipt_sha256=digest,policy=prop.PIN,
                linked_sha256=proof['files'][1]['sha256'],summary=proof['summary'],
                origin_run=prior['run'],origin_commit=prior['commit'])


def publish(store, raw, run, commit):
    linked,_ = prop.reconcile(raw,store.cohort)
    store.bind(sha256(raw).hexdigest())
    store.private()
    writes = 0
    if not store.exists(store.complete):
        for path, data, kind in ((store.obj,raw,'application/zip'),(store.reserved,linked,'application/json')):
            if not store.exists(path):
                etag = store.create(path,io.BytesIO(data),len(data),kind)
                require(archive.verify(store,path,archive.bytes_record(path,data))==etag,'creation race')
                writes += 1
        proof = inspect(store)
        archive.put_bytes(store,store.complete,archive.encode(dict(proof,run=run,commit=commit)))
        writes += 1
    return verify(store),writes


def main(env):
    run,commit = trusted(env)
    temp = Path(env['RUNNER_TEMP']).resolve()
    require(temp.is_dir() and not temp.is_relative_to(prop.ROOT),'isolated worker directory')
    os.umask(0o077)
    job = env['GITHUB_JOB']
    if job=='deliver' and env.get('SECTION')=='anchor':
        keys = prop.cohort(env)
        with (temp/'retained-keys.json').open('xb') as f:
            f.write(keys)
        return
    if job=='deliver' and env.get('SECTION')=='collect':
        require('AZURE_STORAGE_KEY' not in env,'no credentials during publisher access')
        keys = (temp/'retained-keys.json').read_bytes()
        raw = prop.build_archive(keys)
        prop.reconcile(raw,keys)
        with (temp/SOURCE).open('xb') as f:
            f.write(raw)
        return
    if job=='deliver':
        path = temp/SOURCE
        require(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=65_000_000,'source archive')
        with closing(Store(env)) as store:
            store.cohort = prop.cohort(env)
            store.writable = True
            proof,writes = publish(store,path.read_bytes(),run,commit)
        with Path(env['GITHUB_OUTPUT']).open('a') as out:
            print('receipt='+proof['receipt_sha256'],file=out)
            print('projection='+proof['source_sha256'],file=out)
    else:
        require(re.fullmatch('[a-f0-9]{64}',env['EXPECTED_RECEIPT']),'expected receipt')
        with closing(Store(env)) as store:
            store.cohort = prop.cohort(env)
            store.bind(env['EXPECTED_PROJECTION'])
            proof,writes = verify(store,env['EXPECTED_RECEIPT']),0
    summary = dict(proof,job=job,verification_run=run,verification_commit=commit,new_objects=writes)
    if job=='readback' and not proof['summary']['held']:
        from scripts import medical_property_projection
        summary['evaluation'] = medical_property_projection.measure(env)
    with (temp/(job+'-property-aggregate.json')).open('xb') as f:
        f.write(archive.encode(summary))


if __name__ == '__main__':
    try:
        main(os.environ)
    except Exception as e:
        import traceback
        frames = [(Path(t.filename).name,t.lineno) for t in traceback.extract_tb(e.__traceback__)
                  if Path(t.filename).name in ('deliver_property_history.py','institutional_property.py',
                                               'build_combined.py','nyc_property_history.py','medical_property_projection.py','water_projection.py')]
        raise SystemExit('Property verification stopped '+type(e).__name__+' '+str(frames)) from None
