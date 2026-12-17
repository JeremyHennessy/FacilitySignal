"""Read-only comparison of ordinary production downloads with sealed #761 Pages sources.

Argument order: Pages ZIP, all tower CSV, Bellevue-filtered tower CSV, ICF CSV,
Bellevue hospital brief CSV, Kaiser all-38 CSV, Casas Adobes nursing brief CSV,
and Bellevue–Polaris combined CSV.
No network requests, writes, private packs, or deployment actions.
"""
import csv, hashlib, io, json, sys, tarfile, zipfile
from collections import defaultdict
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

def sha(data): return hashlib.sha256(data).hexdigest()
def rows(file):
    data = Path(file).read_bytes()
    return sha(data), list(csv.DictReader(io.StringIO(data.decode('utf-8-sig'))))

page, *file_names = sys.argv[1:]
art = Path(page).read_bytes()
assert sha(art) == '030147e45cca87e29433eb152a00f34afea6032ca6cd989256f8bebc62ed47aa'
expected = {
    './web/nyc-property-refresh/evidence.json': '02a8d34a',
    './web/cms-hospital-fy2024/property-periods.json': 'b4aa66f4',
    './web/cms-hospital-fiscal-detail/statement.json': '6a4aacb7',
    './web/cms-snf-expenses/statement.json': 'f3d7547a',
    './web/cms-qcor-extension/shards/FS-031-07.json': 'icf',
}
source = {}
with zipfile.ZipFile(io.BytesIO(art)) as z, tarfile.open(fileobj=z.open('artifact.tar'), mode='r|*') as t:
    for m in t:
        if m.name == './product/product.js':
            assert sha(t.extractfile(m).read()) == '70e7434cc5617fd27d4116370253fe139e90eef748e563d9946ca080b7a6964e'
        if m.name in expected:
            data = t.extractfile(m).read()
            tag = expected[m.name]
            assert tag == 'icf' or sha(data).startswith(tag)
            source[tag] = (sha(data), json.loads(data))

(all_h, all_t), (site_h, site_t), (icf_h, icf), (brief_h, brief), (hospital_h, hospital), (snf_h, snf), (combo_h, combo) = map(rows, file_names)
city_hash, d = source['02a8d34a']
byn = defaultdict(list)
for s in d['sites']:
    r = dict(zip(d['columns']['FS-182'], s))
    if r['bin_bbl']: byn[r['bin_bbl']].append(r['row'])

def verify_towers(raw, scope):
    oracle = {}
    for pair in scope:
        grouped = defaultdict(lambda: [[], []])
        for j, key in enumerate(['FS-094', 'FS-095']):
            for x in d['properties'].get(pair, {}).get(key, []):
                y = dict(zip(d['columns'][key], x))
                grouped[str(y['system_id'] or '').strip()][j].append(y['row'])
        oracle.update({(pair, system): pair_source for system, pair_source in grouped.items()})
    for r in raw:
        a, b = oracle.pop((r['building_lot'], r['system_id']))
        assert (r['registration_rows'],r['inspection_rows']) == (str(len(a)),str(len(b)))
        for key, values in [('registration_source_rows', a), ('inspection_source_rows', b), ('matching_city_site_rows', byn[r['building_lot']])]:
            assert sorted(r[key].split(' | ') if r[key] else []) == sorted(values)
        assert r['evidence_sha256'] == city_hash
    assert not oracle
    return [len(raw), sum(int(r['registration_rows']) for r in raw), sum(int(r['inspection_rows']) for r in raw)]
all_counts=verify_towers(all_t, byn)
site_counts=verify_towers(site_t, ['1086515/1009620100'])
assert all_counts == [150, 93, 2492] and site_counts == [4, 10, 85]

tower_m = [r for r in brief if r['source_reference']=='1086515/1009620100' and ('Cooling tower' in r['metric'] or 'registered system' in r['metric'])]
assert len(tower_m) == 3
for r in tower_m:
    expected_value = 85 if 'inspection' in r['metric'] else 3 if 'distinct' in r['metric'].lower() else 10
    assert r['directory_ccn']=='330204' and int(r['value'])==expected_value
    assert r['source_or_qualified_pack_sha256']==city_hash
    route = parse_qs(urlsplit(r['facilitysignal_url']).fragment.split('?',1)[1])
    assert route['site'][0] in byn[r['source_reference']]
    assert route['family']==['FS-095' if expected_value==85 else 'FS-094']

assert len(icf)==1
i=icf[0]; icf_src=source['icf'][1]
assert i['source_id']==icf_src['source_id'] and i['source_sha256']==icf_src['source_sha256']
assert [int(i['source_ordinal']),i['survey_event_id'],i['survey_date'],i['row_kind']] in icf_src['records'][i['source_ccn']]['rows']
assert i['source_ccn']=='10G087' and i['source_ordinal']=='61928' and i['row_kind']=='memo' and not i['source_state']

values = {}
for tag, keys in [
    ('b4aa66f4','maintenance plant laundry housekeeping dietary salaries other land improvements buildings leasehold fixed movable minor fixed_assets assets'),
    ('6a4aacb7','maintenance_salary maintenance_nonsalary maintenance_total plant_salary plant_nonsalary plant_total laundry_salary laundry_nonsalary laundry_total housekeeping_salary housekeeping_nonsalary housekeeping_total dietary_salary dietary_nonsalary dietary_total depreciation total_costs gross_revenue net_revenue operating_expense net_income contract_direct')]:
    h, pack = source[tag]
    rec = [r for r in pack['records'] if r[0][:3] == ['775808','050855','CA']]
    assert len(rec)==1
    for k,v in zip(keys.split(),rec[0][1],strict=True): values[k]=(h,v,rec[0][0][3:])
assert len(hospital)==len(values)==38
for r in hospital:
    h,v,dates=values.pop(r['metric'])
    assert [r['report_key'],r['ccn'],r['state'],r['period_begin'],r['period_end']]==['775808','050855','CA',*dates]
    assert r['projection_sha256']==h and r['value_usd']==('' if v is None else str(v))
    assert r['status']==('not_reported' if v is None else 'reported_negative' if int(v)<0 else 'reported_positive' if int(v)>0 else 'reported_zero')

pack_hash, pack=source['f3d7547a']
rec=[r for r in pack['records'] if r[0][:3]==['1421179','035070','AZ']]
assert len(rec)==1
(_, _, _, start, end), amt, flags=rec[0]
assert not flags
exp = {label:(str(v),'/'.join(p)) for label,v,p in zip(pack['labels'],amt,pack['coordinates'],strict=True)}
for r in (r for r in snf if r['evidence_section']=='Nursing costs and charges (USD)'):
    v,p = exp.pop(r['metric'])
    assert [r['directory_ccn'],r['directory_state'],r['source_reference'],r['source_edition_or_fiscal_period']]==['035070','AZ','1421179',start+' to '+end]
    assert r['value']==v and r['source_dataset_or_form']=='CMS-2540-10 · '+p and r['source_or_qualified_pack_sha256']==pack_hash
assert not exp
scope_keys = ['metric','value','unit','source_dataset_or_form','source_reference','source_or_qualified_pack_sha256','facilitysignal_url']
def scoped(data):
    inside = [r for r in data if r['directory_ccn']=='330204' and r['source_reference']=='1086515/1009620100']
    return {tuple(r[k] for k in scope_keys) for r in inside}
assert len(combo)==55 and len(scoped(combo))==9 and scoped(combo)==scoped(brief)
assert {(r['directory_source'],r['directory_ccn']) for r in combo}=={('nursing','025036'),('hospital','330204')}
print(json.dumps({'tower_groups_registrations_inspections':all_counts,'bellevue_tower_groups_registrations_inspections':site_counts,'bellevue_links':len(tower_m),'icf_rows':len(icf),'hospital_measures':len(hospital),'nursing_measures':len(amt),'combined_rows':len(combo),'exact_bellevue_combined_links':len(scoped(combo)),'csv_sha256':[all_h,site_h,icf_h,brief_h,hospital_h,snf_h,combo_h]},indent=2))
