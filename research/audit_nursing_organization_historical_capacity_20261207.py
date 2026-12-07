"""Independent oracle for exact public 2026 group / selected FY2024 report evidence.
No network or writes to production. Keep report periods, historical membership and missingness separate.
"""
import argparse, collections, datetime, hashlib, json, pathlib, tarfile, zipfile
ZIP_SHA='77e51baa96ac1cdca40a81cbd53b5cbb069bc3d7cf2aa4940d25a402594f9e4d'
TAR_SHA='1c2cc2b45da3af0bc06aa3f14b943b4dece64b5840329f7f828b3800e674be22'
PINS={'web/public-directory/nursing.json':'36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce','web/nursing-chain-evidence.json':'93c9c581f78511e79a22255524c14f2b34a62545598a8633eea6bb6efab22322','web/hcris-capacity/snf.json':'fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f'}
FIELDS=['available_beds_at_period_end','available_bed_days']

def sha(b):return hashlib.sha256(b).hexdigest()
def date(s):return datetime.date.fromisoformat(s)
def compact(o):return json.dumps(o,ensure_ascii=False,separators=(',',':')).encode()
def key(r):return r['state'],r['ccn']
def period(r):return r['period_begin']+'/'+r['period_end']

def run(archive,stage=None):
    with archive.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==ZIP_SHA
    files={}
    with zipfile.ZipFile(archive) as z:
        assert z.namelist()==['artifact.tar']
        with z.open('artifact.tar') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==TAR_SHA
        with tarfile.open(fileobj=z.open('artifact.tar'),mode='r|') as tar:
            for member in tar:
                path=member.name.removeprefix('./')
                if member.isfile() and path in {*PINS,'product/product.js'}:
                    assert path not in files;files[path]=tar.extractfile(member).read()
    assert all(sha(files[k])==v for k,v in PINS.items())
    if stage:
        for k,b in files.items():
            path=stage/k;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b)
    directory,chains,pack=(json.loads(files[k]) for k in PINS)
    assert directory['release']==chains['release']=='2026-10-28' and chains['directory_sha256']==PINS['web/public-directory/nursing.json'] and pack['form']=='snf' and pack['version']==1
    providers={key(r):r for r in directory['records']};membership={(st,ccn):g for ccn,st,g in chains['members']};groups={g:(name,size) for g,name,size in chains['groups']}
    assert len(providers)==len(membership)==14686 and set(providers)==set(membership) and len(groups)==612
    assert collections.Counter(g for g in membership.values() if g is not None)=={g:size for g,(_,size) in groups.items()}
    by=collections.defaultdict(list);seen=set()
    for r in pack['records']:
        assert set(r)=={'ccn','state','report_key','period_begin','period_end','measures'} and key(r) in providers and r['report_key'].isdigit() and r['report_key'] not in seen
        assert '2023-10-01'<=r['period_begin']<='2024-09-30' and date(r['period_end'])>=date(r['period_begin']) and set(r['measures'])==set(FIELDS)
        assert all(v is None or type(v) is int and v>=0 for v in r['measures'].values());seen.add(r['report_key']);by[key(r)].append(r)
    assert len(seen)==13408 and len(by)==12894
    for rows in by.values():
        rows.sort(key=lambda x:(x['period_begin'],x['period_end']),reverse=True)
        assert all(a['period_begin']>b['period_end'] for a,b in zip(rows,rows[1:]))
    assigned=[k for k,v in membership.items() if v is not None];unassigned=[k for k,v in membership.items() if v is None]
    scopes=collections.defaultdict(list)
    for k in assigned:
        g=membership[k];scopes[g,''].append(k);scopes[g,k[0]].append(k)
    assert len(scopes)==1949
    headers=['cms_chain_id','cms_group_label','affiliation_edition','reported_jurisdiction_scope','national_member_records','scoped_member_records','report_form','public_projection_sha256','selected_fiscal_period','ccn','reported_state','provider_name','report_coverage','report_key','period_begin','period_end']+[c for f in FIELDS for c in (f,f+'_evidence')]
    digest=hashlib.sha256();cases=collections.Counter();fixture={}
    for (g,st),keys in sorted(scopes.items()):
        keys.sort();name,national=groups[g];periods=sorted({period(r) for k in keys for r in by[k]},reverse=True)
        for selected in ['']+periods:
            records=[r for k in keys for r in by[k] if not selected or period(r)==selected]
            matched={key(r) for r in records};assert not selected or len(records)==len(matched)
            values=[]
            for f in FIELDS if selected else []:
                nums=[r['measures'][f] for r in records if r['measures'][f] is not None]
                values.append([f,len(nums),len(records)-len(nums),sum(nums) if nums else None])
            prefix=[g,name,directory['release'],st or 'All jurisdictions',national,len(keys),'CMS-2540-10',PINS['web/hcris-capacity/snf.json'],selected or 'All individual reports']
            rows=[headers]
            for k in keys:
                base=prefix+[k[1],k[0],providers[k]['name']];matches=[r for r in by[k] if not selected or period(r)==selected]
                if not matches:rows.append(base+['no_report_in_selected_period' if by[k] else 'no_matching_historical_report','','','']+['','not_applicable_no_report']*len(FIELDS))
                for r in matches:
                    vals=[]
                    for f in FIELDS:
                        v=r['measures'][f];vals.extend([v,'not_reported' if v is None else 'reported_zero' if v==0 else 'reported_positive'])
                    rows.append(base+['matching_report',r['report_key'],r['period_begin'],r['period_end']]+vals)
            metrics=[g,st,selected,len(keys),len(matched),len(records),values]
            digest.update(compact([metrics,rows])+b'\n');cases['all_period_scopes' if not selected else 'exact_period_scopes']+=1;cases['export_rows']+=len(rows)-1;cases['member_scope_comparisons']+=len(keys)
            if g=='507' and st in ('','AZ') and selected in ('','2024-01-01/2024-12-31'):fixture[(st or 'national')+':'+(selected or 'all')]={'members':len(keys),'matched_members':len(matched),'reports':len(records),'measures':values}
    return {'status':'PASS_INDEPENDENT_EXACT_PUBLIC_REPORT_ORACLE','source_pins':PINS,'zip_sha256':ZIP_SHA,'tar_sha256':TAR_SHA,'providers':14686,'groups':612,'assigned_members':len(assigned),'unassigned_members':len(unassigned),'historical_reports':len(seen),'matched_providers':len([k for k in providers if by[k]]),'assigned_reports':sum(len(by[k]) for k in assigned),'assigned_members_with_reports':sum(bool(by[k]) for k in assigned),'unassigned_reports':sum(len(by[k]) for k in unassigned),'unassigned_members_with_reports':sum(bool(by[k]) for k in unassigned),'distinct_fiscal_periods':len({period(r) for r in pack['records']}),'assigned_fiscal_periods':len({period(r) for k in assigned for r in by[k]}),'overlap_provider_count':0,'scopes':len(scopes),'cases':dict(cases),'oracle_sha256':digest.hexdigest(),'fixture_507':fixture,'limits':['2026 reported group membership is not historical membership or legal ownership.','Selected FY2024 public report cohort is not a complete financial statement or current capacity.','No sums across distinct periods; missing report and missing measure stay separate.','Offline verification only; no data acquisition, Azure write, publication or browser acceptance.']}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('archive',type=pathlib.Path);p.add_argument('--stage',type=pathlib.Path);a=p.parse_args();print(json.dumps(run(a.archive,a.stage),indent=2,sort_keys=True))
