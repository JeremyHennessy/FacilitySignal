"""Rebuild the two national factual summaries from three pinned, read-only private editions."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from build_combined import require, sha
from scripts import archive_sdwis_medical as sdwis
from scripts import federal_award_markets as awards
from scripts import water_admission as previous

ROOT = previous.ROOT
PATH = 'web/federal-context/summary.json'
ORIGIN = 'verified-federal-aggregates'
DECISION = 'research/federal_context_admission_20261214.json'
APPROVAL = '2c754dfab953927d3f4d891781c49f958726ced8000f56fe17e07d512ab0ecdb'
DIGEST = '3c36e722b0044f8609b0ee70417cbdad62154916f27c7f0f649aa42c89d242c1'
FILE = dict(path=PATH, bytes=6090, sha256=DIGEST, origin=ORIGIN)
WATER = '049ee8dea9d019e82e25ec821b1093d027e2b3cc6a525b8fa0bfd94f38476a02'
RECEIPTS = {'va':'43ace617cfa2b6d95b4f3357827b8b56a6b30c05e1e187ae0337d7470f96d97f',
            'hhs':'af8b26df08aa31e1e9cdbc44ee92f50e2c0f8a832e81b18d53cfebd6548deeba'}


def encode(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False, separators=(',',':')).encode()


def project(contracts, water):
    require(contracts['source_id']=='FS-060' and contracts['status']=='PASS' and
            contracts['from_date']=='2026-10-01' and contracts['through']=='2026-10-31' and
            contracts['confirmed_facilities']==contracts['public_rows']==contracts['recipient_identifiers']==0 and
            contracts['selected_codes']==awards.NAICS, 'contract scope')
    markets = {}
    for agency, (digest, total) in awards.PINS.items():
        s = contracts['departments'][agency]
        require(s['source_sha256']==digest and s['receipt_sha256']==RECEIPTS[agency] and
                s['rows']==total==sum(s['region_counts'].values()), 'archived award scope')
        market = dict(edition=digest, retrieved=s['retrieved_at'], total=total, regions=s['region_counts'], sectors={})
        for code in awards.NAICS:
            amounts = s['industries'].get(code, {})
            regions = s['selected_industry_regions'].get(code, {})
            count = sum(regions.values())
            require(count==amounts.get('count',0) and set(regions)<=set(s['region_counts']), 'industry balance')
            market['sectors'][code] = dict(count=count, regions=regions, reported=amounts.get('reported',0),
                amount=amounts['sum_of_reported_award_amounts_usd'] if amounts.get('reported',0)>=3 else None)
        markets[agency] = market
    require(water['quarter']=='2026Q3' and water['eligible_keys']==2435 and water['facility_links']==0 and
            not water['public_promotion'] and not water['retained_individual_records'], 'SDWIS scope')
    source = water['history']
    result = {k:water[k] for k in ('quarter','system_keys','eligible_keys','unresolved','primary_flag')}
    for key, value in source.items():
        result[key] = {k:value[k] for k in ('systems','rows','distinct_keys','repeated_rows','excluded')}
    v = source['VIOLATIONS_ENFORCEMENT']
    result.update(violations=v['distributions']['category'], health=v['distributions']['health_based'],
                  linked_actions=v['enforcement_keys'], action_categories=v['enforcement_category'],
                  with_actions=v['violations_with_action'], pairs=v['violation_enforcement_pairs'],
                  results=source['LCR_SAMPLES']['distributions']['contaminant'], edition=sdwis.SOURCE)
    # Only full source calendar-year buckets within a single snapshot. No annual rates.
    result['years'] = [[year, source['SITE_VISITS']['distributions']['visit_year'][str(year)],
                        v['distributions']['start_year'][str(year)]] for year in range(2016,2026)]
    return encode(dict(version=1, markets=markets, industries=awards.NAICS, water=result))


def policy(root=ROOT):
    path = root/DECISION
    require(path.is_file() and not path.is_symlink() and sha(path)==APPROVAL, 'national aggregate policy')
    d = json.loads(path.read_bytes())
    require(d['admitted']==FILE and not d['raw_records'] and d['sdwis_receipt']==WATER and
            d['award_receipts']==RECEIPTS and d['minimum_amount_group']==3 and d['facility_links']==0,
            'aggregate approval')
    return dict(decision=APPROVAL, summary=DIGEST, water=WATER, contracts=RECEIPTS)


def validate(raw):
    require(len(raw)==FILE['bytes'] and hashlib.sha256(raw).hexdigest()==DIGEST, 'national summary hash')
    return json.loads(raw)


def check_manifest(m, required=False):
    relevant = [x for x in m['files'] if x['origin']==ORIGIN or x['sha256']==DIGEST or
                x['path'].startswith(('web/federal-context/','product/federal-context/')) or
                x['path'].split('/')[-1] in ('sdwis-medical.json','quarterly-counts.json','federal-award-markets.json')]
    if not relevant and 'federal_context' not in m and not required:
        return False
    require(relevant==[FILE] and m.get('federal_context')==policy() and previous.check_manifest(m,required=True),
            'federal aggregate coverage')
    return True


def append_projection(out, root, m):
    env = os.environ
    sdwis.archive.run_key(env)
    require(env['GITHUB_WORKFLOW_REF']=='JeremyHennessy/FacilitySignal/.github/workflows/regulatory-pages-deployment.yml@refs/heads/main'
            and env['GITHUB_EVENT_NAME'] in ('push','workflow_dispatch') and env['GITHUB_JOB']=='prepare', 'trusted preparation')
    dest = (out/PATH).parent
    require(root.resolve()==ROOT and not out.resolve().is_relative_to(ROOT) and not out.is_symlink()
            and not (out/'web').is_symlink() and not dest.exists() and not dest.is_symlink()
            and not (root/PATH).parent.exists() and not check_manifest(m),'isolated summary')
    proof = policy(root)
    with TemporaryDirectory() as tmp, closing(awards.Reader(env)) as store:
        contracts = awards.restore(store,Path(tmp))
        water, _ = sdwis.restore(store,Path(tmp),WATER)
    raw = project(contracts,water['summary'])
    validate(raw)
    dest.mkdir()
    with (out/PATH).open('xb') as f:
        f.write(raw)
    require(sha(out/PATH)==DIGEST,'national aggregate output')
    m['files'].append(dict(FILE))
    m['federal_context'] = proof
    m['runtime_files'] += 1
    m['runtime_bytes'] += len(raw)
    check_manifest(m,required=True)
