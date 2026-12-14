"""Verify the already measured national aggregate, then archive and independently restore it."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import azure_national_archive as archive
from build_combined import check_integrity, readonly, require, sha
from scripts import azure_source_archive as storage
from scripts import azure_verified_extension as ext
from scripts.archive_environment_state import write_aggregate
from scripts import sdwis_medical_history as data

WORKFLOW = 'JeremyHennessy/FacilitySignal/.github/workflows/sdwis-medical-history.yml@refs/heads/main'
KEY = 'epa-sdwis-medical-service-history'
SOURCE = '4d92d5f46b423742d5fd608257dc63ef666a832d9211199c28434cd8f41dccb0'
OBSERVATION = 'e8753ac700c884d79c1459254765f9a35267b17f45e430f1b859808ee6bcae62'
COLLECTOR = 'a78436daf0d5b9d2cfb2ce499d0ab38ec89ae32f'


def check(raw):
    require(sha256(raw).hexdigest() == OBSERVATION, 'national medical water evidence changed')
    observation = json.loads(raw)
    s, m = observation['summary'], observation['publisher']
    require(m['sha256'] == SOURCE and m['url'] == data.URL and m['dictionary'] == data.DOC and
            s['quarter'] == '2026Q3' and s['system_keys'] == s['eligible_keys'] + s['unresolved'] == 2446 and
            sum(s['primary_flag'].values()) == s['eligible_keys'] == 2435 and
            s['public_promotion'] is False and s['retained_individual_records'] == s['facility_links'] == 0,
            'service area contract')
    require(set(s['members']) == set(data.FIELDS) and set(s['history']) == set(data.FIELDS)-{'SERVICE_AREAS'},
            'member inventory')
    for key, fields in data.FIELDS.items():
        member = s['members'][key]
        require(tuple(member['retained_for_counting']) == fields and set(fields) <= set(member['columns']),
                'field inventory')
        if key == 'SERVICE_AREAS':
            continue
        h = s['history'][key]
        require(h['systems'] <= s['eligible_keys'] and h['rows'] == member['selected'] <= member['rows']
                and h['rows'] == h['distinct_keys'] + h['repeated_rows'] + sum(h['excluded'].values())
                and all(sum(counts.values()) == h['distinct_keys'] for counts in h['distributions'].values()),
                'history partition')
    v = s['history']['VIOLATIONS_ENFORCEMENT']
    require(v['enforcement_keys'] == sum(v['enforcement_category'].values()) and
            v['violations_with_action'] <= v['distinct_keys'] <= v['rows'] and
            v['violation_enforcement_pairs'] <= v['rows']-v['excluded']['missing_id'], 'linked actions')
    m.update(qualification_run=49409140652, collector=COLLECTOR, qualification_sha256=OBSERVATION,
             source_register='FS-064', retention='Aggregate counts only. Raw ZIP and identifiers discarded.')
    s.update(aggregate_rows=1, source_rows_screened=sum(item['rows'] for item in s['members'].values()),
             counting_limits='Use system plus visit, system plus sample plus result, system plus violation, '
             'and system plus linked action keys. Unkeyed violation rows excluded from both incident and '
             'linked action counts. Health flags are publisher labels. Year buckets include reported early '
             'years without asserting that a date is valid. Do not interpret unclassified result signs, '
             'missing primary flags or conflicting enforcement categories. No numeric concentrations retained.')
    return m, s


class Reader(storage.SourceAzure):
    def create(self, *args, **kwargs):
        raise ValueError('read only')


def restore(store, folder, pin=None):
    rec = storage.existing(store, KEY, SOURCE)
    require(rec is not None and rec['public_promotion'] is False, 'completed private edition required')
    name = storage.prefix_for(KEY, SOURCE)+'/complete.json'
    before, digest, head = ext.read_small(store, name, pin)
    require(before == rec, 'completion drift')
    for f in rec['files']:
        ext.fetch_verified(store, rec['payload_prefix']+'/'+f['path'], f, folder/f['path'])
    path = folder/'projection.sqlite3'
    audit = json.loads((folder/'audit.json').read_bytes())
    with closing(readonly(path)) as db:
        check_integrity(db)
        (key, literal), = db.execute('SELECT id,summary_json FROM aggregate_evidence').fetchall()
        summary = json.loads(literal)
    require(key == 1 and summary == audit['summary'] == rec['summary'] and
            audit['publisher'] == rec['publisher'] and sha(path) == audit['projection_sha256'] and
            audit['publisher']['qualification_sha256'] == OBSERVATION and summary['public_promotion'] is False,
            'restored aggregate changed')
    require(ext.read_small(store, name, digest)[2] == head, 'unstable edition')
    return rec, digest


def main(env):
    run, commit = archive.run_key(env)
    job = env['GITHUB_JOB']
    require(env['GITHUB_EVENT_NAME'] == 'push' and env['GITHUB_WORKFLOW_REF'] == WORKFLOW and
            env['GITHUB_RUN_ATTEMPT'] == '1' and job in ('deliver','readback'), 'trusted push only')
    os.umask(0o077)
    root = Path(env['RUNNER_TEMP']).resolve()
    require(not root.is_relative_to(Path(__file__).resolve().parents[1]), 'isolated runner')
    source = root/'reviewed'/'sdwis-medical.json'
    require(source.is_file() and not source.is_symlink() and source.stat().st_size < 50000, 'pinned evidence')
    publisher, summary = check(source.read_bytes())
    created = False
    pin = None if job == 'deliver' else env['EXPECTED_RECEIPT']
    cls = storage.SourceAzure if job == 'deliver' else Reader
    with closing(cls(env)) as store, TemporaryDirectory(dir=root) as temp:
        folder = Path(temp)
        national = storage.national_manifest(store)
        if job == 'deliver' and storage.existing(store, KEY, SOURCE) is None:
            path = folder/'projection.sqlite3'
            write_aggregate(path, summary)
            audit = dict(publisher=publisher, summary=summary, projection_sha256=sha(path),
                         projection_bytes=path.stat().st_size, reuse_review='pending', public_promotion=False)
            storage.publish(store, KEY, publisher, path, audit, folder, national)
            created = True
        (folder/'restore').mkdir()
        rec, digest = restore(store, folder/'restore', pin)
        require(rec['summary'] == summary and rec['publisher'] == publisher, 'pinned artifact mismatch')
        ext.unchanged(store, national)
        store.private()
    if job == 'deliver':
        with Path(env['GITHUB_OUTPUT']).open('a') as f:
            print('receipt='+digest, file=f)
    proof = dict(run=run, commit=commit, source_sha256=SOURCE, receipt_sha256=digest, observation=OBSERVATION,
                 created=created, checksummed_files=2, job=job, verified=True, summary=summary)
    with (root/'quarterly-counts.json').open('xb') as f:
        f.write(archive.encode(proof))


if __name__ == '__main__':
    main(os.environ)
