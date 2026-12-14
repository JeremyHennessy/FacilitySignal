"""Restore pinned environmental and facility sources. Never join program numbers across systems."""
from collections import Counter,defaultdict
from contextlib import closing
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import azure_national_archive as archive
from build_combined import require,sha,readonly
from scripts import archive_epa_air_institutional as air
from scripts import archive_echo_air_emissions_institutional as echo
from scripts import archive_usgs_hospital_structures as usgs
from scripts import archive_epa_frs_institutional as frs
from scripts import audit_azure_archive_inventory as inv
from scripts import azure_source_archive as storage
from scripts import azure_verified_extension as ext
from scripts import cross_source_candidate_evidence as candidates

WORKFLOW='JeremyHennessy/FacilitySignal/.github/workflows/epa-environmental-history.yml@refs/heads/main'
LEDGER='ea906a13a348da8a9dc5bf8c9d65685a09b8cd54bb9d081be4b7b0060689dd1c'
NEW={
 'epa-icis':('epa-icis-air-institutional-history','ca3c82cc6ace63a956938dd2f42808749f774cf767fe8af3a3e6be2616a1123f'),
 'usgs':('usgs-hospital-structure-candidates','841a46a61d75088b94e676149a5bb56ae7d47cdd9c1816981f2683b6a4797af1'),
 'echo':('epa-echo-air-emissions-institutional-history','c50fbf73ea027e155500d6bb1a032e2f03666ca0dcce7906705a08c58c65b4ae')
}


class Reader(storage.SourceAzure):
    def create(self,*args,**kwargs):
        raise ValueError('read only')


def metadata():
    require(sha(inv.LEDGER)==LEDGER,'source inventory changed')
    ledger=json.loads(inv.LEDGER.read_bytes())
    inv.totals(ledger)
    keys=dict(NEW,**{name:v[:2] for name,v in candidates.LANES.items()})
    pins={}
    for lane,(key,digest) in keys.items():
        pin,=[p for p in ledger['receipts'] if (p['key'],p['source_sha256'])==(key,digest)]
        require({f['path'] for f in pin['files']}=={'projection.sqlite3','audit.json'} and len(pin['files'])==2,
                'source inventory')
        pins[lane]=pin
    return ledger,pins


def restore_extra(store,root,national,lane,pin,packs,eligible,frs_receipt):
    name=storage.prefix_for(pin['key'],pin['source_sha256'])+'/complete.json'
    receipt,digest,head=ext.read_small(store,name)
    inv.source_matches(receipt,pin,national)
    identity=receipt['publisher']['identity']
    if lane=='echo':
        require(identity['parent_source_sha256']==candidates.LANES['epa-frs'][1] and
                identity['parent_receipt_sha256']==frs_receipt,'archived ECHO parent')
    else:
        require(identity['directory_pins']==packs,'directory drift')
    folder=root/lane
    folder.mkdir(mode=0o700)
    for entry in pin['files']:
        ext.fetch_verified(store,receipt['payload_prefix']+'/'+entry['path'],entry,folder/entry['path'])
    path=folder/'projection.sqlite3'
    audit=json.loads((folder/'audit.json').read_bytes())
    require(audit['summary']==receipt['summary'] and audit['publisher']==receipt['publisher'] and
            audit['projection_sha256']==sha(path),'audit parity')
    if lane=='echo':
        echo.recover(path,receipt['summary'],eligible)
    else:
        (air if lane=='epa-icis' else usgs).recover(path,receipt['summary'])
    require(ext.read_small(store,name,digest)[2]==head,'changed receipt')
    return digest,receipt['summary']


def buckets(db):
    """Classify both ends before joining. Keep every retained emissions observation once."""
    return db.execute("""
       WITH degrees AS (
           SELECT registry_id, dataset, provider_state, ccn,
                  count(*) OVER (partition by registry_id) AS sources,
                  count(*) OVER (partition by dataset,provider_state,ccn) AS providers
           FROM provider_candidates
       ), candidates AS (
           SELECT registry_id, CASE WHEN max(sources)=1 AND max(providers)=1
                                    THEN 'one_to_one_candidate' ELSE 'ambiguous_candidate' END AS relation
           FROM degrees GROUP BY registry_id
       )
       SELECT e.registry_id, c.relation, e.program, e.reporting_year, e.year_state, count(*)
       FROM historical.emissions AS e
       LEFT JOIN candidates AS c ON e.registry_id=c.registry_id COLLATE BINARY
       GROUP BY e.registry_id,c.relation,e.program,e.reporting_year,e.year_state
       ORDER BY 1,2,3,4,5
    """).fetchall()


def link(registry,pairs,observations):
    records=defaultdict(list)
    by_id=defaultdict(set)
    by_provider=defaultdict(set)
    for reg,key in pairs:
        require(reg in registry and key not in by_id[reg],'registry membership')
        by_id[reg].add(key)
        by_provider[key].add(reg)
    require(set(by_id)==set(registry),'unpaired registries')
    for reg,relation,program,year,state,count in observations:
        require(reg in registry and count>0 and relation is not None,'emissions without parent')
        records[reg].append((relation,program,year,state,count))
    categories=defaultdict(Counter)
    matched=set()
    for reg,providers in by_id.items():
        unique=len(providers)==1 and len(by_provider[next(iter(providers))])==1
        relation='one_to_one_candidate' if unique else 'ambiguous_candidate'
        metric=categories[relation]
        metric['registries']+=1
        metric['pairs']+=len(providers)
        metric['with_observations' if reg in records else 'without_observations']+=1
        if reg in records:
            matched.update(providers)
        for kind,program,year,state,count in records.get(reg,()):
            require(kind==relation,'candidate degrees')
            metric['rows']+=count
            metric[program]+=count
    return records,dict(categories),matched


def time_series(root,lane):
    # source_table and the source-native time literal are both part of the key.
    prefix='program_key' if lane=='epa-icis' else 'program_key,activity_location'
    with closing(readonly(root/lane/'projection.sqlite3')) as db:
        result=defaultdict(list)
        rows=db.execute('SELECT '+prefix+',source_table,date_year_or_state,source_rows FROM historical_source_counts ORDER BY 1,2,3,4')
        for row in rows:
            result[candidates.native_key(lane,row[:-3])].append(tuple(row[-3:]))
    return result


def restore(store,root):
    ledger,pins=metadata()
    national=ext.national_manifest(store)
    pairs,proofs,eligible=candidates.restore(store,root,ledger)
    _,packs,_=frs.load_directory()
    base=proofs['epa-frs']['completion_receipt_sha256']
    with closing(readonly(root/'epa-frs'/'projection.sqlite3')) as db:
        registry={r[0] for r in db.execute('SELECT registry_id FROM registry')}
        parent=[(r[0],r[1:]) for r in db.execute('SELECT registry_id,dataset,provider_state,ccn FROM provider_candidates')]
    require(len(registry)==420 and len(parent)==421 and len(eligible)==28415,'source counts')
    for lane in NEW:
        digest,summary=restore_extra(store,root,national,lane,pins[lane],packs,registry,base)
        proofs[lane]=dict(completion_receipt_sha256=digest,source_sha256=pins[lane]['source_sha256'],
                          checksum_files=2,archive_key=pins[lane]['key'])
        if lane=='echo':
            continue
        with closing(readonly(root/lane/'projection.sqlite3')) as db:
            col='objectid' if lane=='usgs' else 'program_key'
            rows=db.execute('SELECT '+col+',dataset,provider_state,ccn FROM provider_candidates').fetchall()
            require(len(rows)==summary['candidate_pair_rows'] and all(r[1:] in eligible for r in rows),'typed keys')
            pairs.update((lane,candidates.native_key(lane,row[:1]),*row[1:]) for row in rows)
            proofs[lane]['candidate_pairs']=len(rows)
    with closing(readonly(root/'epa-frs'/'projection.sqlite3')) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('ATTACH DATABASE ? AS historical',((root/'echo'/'projection.sqlite3').resolve().as_uri()+'?mode=ro',))
        series,bands,matched=link(registry,parent,buckets(db))
    require(len(series)==94 and sum(v['rows'] for v in bands.values())==14073 and
            bands['one_to_one_candidate']['pairs']==400 and bands['ambiguous_candidate']['pairs']==21,
            'registry rows multiplied or omitted')
    totals=Counter()
    for metric in bands.values():
        totals.update(metric)
    require(totals['EIS']==14046 and totals['E-GGRT']==27 and totals['without_observations']==326,
            'native program preservation')
    sources=defaultdict(set)
    for lane,id,*provider in pairs:
        sources[lane].add(tuple(provider))
    histories={}
    for lane in ('epa-rcra','epa-npdes','epa-icis'):
        history=time_series(root,lane)
        provider_keys={tuple(record[2:]) for record in pairs if record[0]==lane and record[1] in history}
        counts=Counter()
        for records in history.values():
            for table,year,number in records:
                counts[table]+=number
        histories[lane]=dict(distinct_programs_with_history=len(history),candidate_directory_records=len(provider_keys),
                             overlapping_echo_candidates=len(provider_keys & matched),source_table_rows=dict(counts))
    ext.unchanged(store,national)
    return dict(status='PASS',sources=proofs,inventory=LEDGER,files=2*len(proofs),eligible=len(eligible),buckets=bands,
                history=histories,provider_records_with_echo_candidates=len(matched),
                overlap_by_source={k:len(v & matched) for k,v in sources.items()},
                registry_observations=len(registry),echo_registry_ids=len(series),emission_observations=14073,
                unit_conversions=0,confirmed_properties=0,publisher_requests=0,azure_writes=0,public_rows=0,
                limit='Exact FRS registry identifiers only. Provider relationships remain candidates. Source totals overlap. No exposure, property, compliance, equipment or award inference.')


def main(env):
    run,commit=archive.run_key(env)
    require(env['GITHUB_EVENT_NAME']=='push' and env['GITHUB_RUN_ATTEMPT']=='1' and
            env['GITHUB_JOB']=='restore' and env['GITHUB_WORKFLOW_REF']==WORKFLOW,'protected restore only')
    os.umask(0o077)
    runner=Path(env['RUNNER_TEMP']).resolve()
    require(not runner.is_relative_to(inv.ROOT),'outside checkout')
    with closing(Reader(env)) as store, TemporaryDirectory(dir=runner) as temp:
        result=restore(store,Path(temp))
    with (runner/'environmental-history.json').open('xb') as f:
        f.write(archive.encode(dict(result,run=run,commit=commit)))


if __name__=='__main__':
    try:
        main(os.environ)
    except Exception as exc:
        import traceback
        print('Archive join held',type(exc).__name__,[(Path(f.filename).name,f.lineno)
              for f in traceback.extract_tb(exc.__traceback__) if 'scripts/' in f.filename])
        raise SystemExit(1) from None
