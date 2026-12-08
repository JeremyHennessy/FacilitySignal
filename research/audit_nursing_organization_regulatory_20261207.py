"""Reconcile existing published nursing group membership with regulatory record counts.
Offline, exact sealed public Pages artifact only; no publisher, Azure or serving changes.
Counts are source observations, not unique inspections, current compliance or property risk.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import tarfile
import zipfile

ZIP_SHA = '77e51baa96ac1cdca40a81cbd53b5cbb069bc3d7cf2aa4940d25a402594f9e4d'
TAR_SHA = '1c2cc2b45da3af0bc06aa3f14b943b4dece64b5840329f7f828b3800e674be22'
ROOT = 'web/cms-nursing-regulatory/'
PINS = {
    'web/public-directory/nursing.json': '36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce',
    'web/nursing-chain-evidence.json': '93c9c581f78511e79a22255524c14f2b34a62545598a8633eea6bb6efab22322',
    'web/public-directory/nursing-health.json': '34d86813b4abc6bc6453dbb1cbacec847a0d1d330e0a5de1e622b39f7f4e2707',
    'web/public-directory/nursing-fire.json': '60365b05b5241c289049eaea04c39cecce53ee6aebbfb719b5577a315bdba0f0',
    ROOT+'manifest.json': '509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948',
}

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def run(path):
    with path.open('rb') as f:
        need(hashlib.file_digest(f,'sha256').hexdigest()==ZIP_SHA,'sealed ZIP drift')
    with zipfile.ZipFile(path) as z:
        need(z.namelist()==['artifact.tar'],'ZIP member scope')
        with z.open('artifact.tar') as f:
            need(hashlib.file_digest(f,'sha256').hexdigest()==TAR_SHA,'sealed tar drift')
        with tarfile.open(fileobj=z.open('artifact.tar'),mode='r|') as t:
            files={}
            for member in t:
                name=member.name.removeprefix('./')
                if member.isfile() and (name in PINS or name.startswith(ROOT+'shards/')):
                    need(name not in files,'duplicate payload path')
                    files[name]=t.extractfile(member).read()
    for name,pin in PINS.items():
        need(sha(files[name])==pin,'source pin '+name)
    directory,chains,health,fire,manifest=(json.loads(files[name]) for name in PINS)
    need(all(x['release']=='2026-10-28' for x in (directory,chains,health,fire,manifest)),'edition')
    need(chains['directory_sha256']==manifest['directory_sha256']==PINS['web/public-directory/nursing.json'],'directory pin')
    providers={(r['state'],r['ccn']):r for r in directory['records']}
    membership={(st,ccn):gid for ccn,st,gid in chains['members']}
    groups={gid:(name,size) for gid,name,size in chains['groups']}
    need(len(providers)==len(directory['records'])==len(membership)==len(chains['members'])==14686 and set(providers)==set(membership),'exact provider identity')
    need(len(groups)==len(chains['groups'])==612,'group identity')
    sizes=Counter(g for g in membership.values() if g is not None)
    need(sizes=={g:size for g,(_,size) in groups.items()} and sum(sizes.values())==10227,'member population')
    families=sorted(manifest['sources'])
    need(len(families)==5 and len(manifest['shards'])==415,'regulatory scope')
    expected_shards={ROOT+'shards/'+k+'.json' for k in manifest['shards']}
    need(set(files)==set(PINS)|expected_shards,'exact shard membership')
    detail={}
    totals=Counter()
    for bucket,pin in manifest['shards'].items():
        raw=files[ROOT+'shards/'+bucket+'.json']
        need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'shard digest '+bucket)
        d=json.loads(raw);st=bucket.split('-')[0]
        need(d['bucket']==bucket and d['release']==manifest['release'] and len(d['records'])==pin['providers'],'shard scope')
        counts=Counter()
        for ccn,rows in d['records'].items():
            key=(st,ccn)
            need(key in providers and key not in detail and set(rows)==set(families),'exact regulatory association')
            for family,records in rows.items():
                need(all(len(r)==len(manifest['sources'][family]['fields']) for r in records),'field width')
                counts[family]+=len(records)
            detail[key]={k:len(v) for k,v in rows.items()}
        need(dict(counts)==pin['rows'],'shard count parity '+bucket)
        totals.update(counts)
    need(set(detail)==set(providers),'full provider coverage')
    need(dict(totals)=={k:v['source_rows'] for k,v in manifest['sources'].items()},'source totals parity')
    aggregate_checks={}
    for family,pack in [('health_citations',health),('fire_citations',fire)]:
        agg={(r['state'],r['ccn']):r['citation_rows'] for r in pack['records']}
        need(len(agg)==len(pack['records']) and sum(agg.values())==pack['row_count']==totals[family],'aggregate count parity')
        mismatches=sum(detail[k][family]!=agg.get(k,0) for k in providers)
        unmatched=set(agg)-set(providers)
        need(mismatches==0 and not unmatched,'aggregate/detail exact-key parity '+family)
        aggregate_checks[family]={'groups':len(agg),'observations':sum(agg.values()),'exact_provider_count_mismatches':mismatches,'unmatched_aggregate_groups':len(unmatched)}
    scopes=defaultdict(list)
    for key,gid in membership.items():
        if gid is not None:
            scopes[gid,''].append(key);scopes[gid,key[0]].append(key)
    def report(keys):
        return {f:{'members_with_rows':sum(detail[k][f]>0 for k in keys),
                   'members_without_rows':sum(detail[k][f]==0 for k in keys),
                   'source_observations':sum(detail[k][f] for k in keys)} for f in families}
    assigned=[k for k,gid in membership.items() if gid is not None]
    unassigned=[k for k,gid in membership.items() if gid is None]
    grouped={g:report(keys) for g,keys in sorted(scopes.items())}
    for f in families:
        for scope in ('', 'state'):
            selected=[v[f] for (g,st),v in grouped.items() if bool(st)==bool(scope)]
            need(all(sum(x[k] for x in selected)==report(assigned)[f][k] for k in report(assigned)[f]),'scope rollup parity')
        need(report(assigned)[f]['source_observations']+report(unassigned)[f]['source_observations']==totals[f],'partition count parity')
    return {'status':'PASS_OFFLINE_PUBLIC_SOURCE_ASSOCIATION', 'sealed_zip_sha256':ZIP_SHA,'sealed_tar_sha256':TAR_SHA,'source_pins':PINS,'edition':manifest['release'],'providers':len(providers),'groups':len(groups),'assigned':len(assigned),'unassigned':len(unassigned),'shards_verified':len(expected_shards),'families':families,'source_totals':dict(totals),'aggregate_checks':aggregate_checks,'national_and_state_scopes':len(scopes),'assigned_coverage':report(assigned),'unassigned_coverage':report(unassigned),'group_507_AZ':{'members':len(scopes['507','AZ']),'regulatory':grouped['507','AZ']},'scope_metrics_sha256':sha(json.dumps([[list(k),v] for k,v in grouped.items()],sort_keys=True,separators=(',',':')).encode()),'limits':['No new data publication or live qualification.','Members without source rows are missing matching historical evidence, not proven zero violations or no inspections.','Separate source observations cannot be summed as unique inspections or current risk.','Reported group membership is not legal or property ownership.']}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('artifact',type=Path)
    args=parser.parse_args()
    print(json.dumps(run(args.artifact),indent=2,sort_keys=True))
