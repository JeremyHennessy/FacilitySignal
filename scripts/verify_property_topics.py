"""Cross-check exact CMS tags, periods, provider-family positions and exports, with the prior 20 intact."""
import argparse
from collections import Counter, defaultdict
import csv
from io import BytesIO, TextIOWrapper
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from build_combined import require,sha
from scripts import verify_nursing_fiscal_links as old

ROOT = Path(__file__).resolve().parents[1]
KEY = 'nursing_infrastructure_and_operating_periods_20261214'
UTIL = ROOT/'research/product_data_utilization_20261201.json'
ADDITIONS = {
    'fire_protection': ['K0344', 'K0347', 'K0355', 'K0400'],
    'smoke_barriers': ['K0362', 'K0363', 'K0371', 'K0372', 'K0374', 'K0379', 'K0761', 'K0771'],
    'mechanical': ['K0522', 'K0523', 'K0781', 'K0900', 'K0901'],
    'elevators': ['K0531', 'K0532'],
    'electrical_testing': ['K0511', 'K0912', 'K0914', 'K0917', 'K0920', 'K0921'],
    'critical_power': ['F0906', 'K0915', 'K0916'],
    'medical_supply': ['K0902', 'K0904', 'K0905', 'K0906', 'K0908', 'K0909', 'K0910', 'K0926', 'K0927', 'K0929', 'K0930'],
    'medical_equipment': ['F0907', 'F0909', 'F0919', 'K0924', 'K0928'],
    'construction': ['K0311', 'K0321', 'K0324', 'K0541', 'K0791'],
}


def verify(runtime, source=None):
    base = json.loads(UTIL.read_bytes())[KEY]['evidence']['public_tag_review']
    fields = dict(base['groups'],**ADDITIONS)
    topic = {tag:k for k,group in fields.items() for tag in group}
    require(len(topic)==sum(map(len,fields.values()))==69 and len(fields)==17,'nonoverlapping literal groups')
    def read(name,pin):
        file = runtime/'web'/name
        require(sha(file)==pin,'runtime source pin')
        return json.loads(file.read_bytes())
    manifest = read('cms-nursing-regulatory/manifest.json',old.pins.BASE_PIN)
    reports = read('hcris-capacity/snf.json',old.PERIODS)
    windows = defaultdict(list)
    for item in reports['records']:
        windows[item['state'],item['ccn']].append((item['period_begin'],item['period_end'],item['report_key']))
    summary, observed = {}, Counter()
    matched, period = set(), Counter()
    population = 0
    for shard,record in manifest['shards'].items():
        batch = read('cms-nursing-regulatory/shards/'+shard+'.json',record['sha256'])
        for ccn,r in batch['records'].items():
            identity = (shard[:2],ccn)
            for family in old.pins.MEMBERS:
                for row in r[family]:
                    population += 1
                    day,tag = row[0],row[2]
                    if tag not in topic:
                        continue
                    require((tag.startswith('F'))==(family=='health_citations'),'family')
                    observed[identity,family,day,tag,row[5]] += 1
                    for k in (tag,topic[tag],'any_selected_tag'):
                        v = summary.setdefault(k,dict(rows=0,providers=set(),first=day,last=day))
                        v['providers'].add(identity)
                        v['rows'] += 1
                        v['first'] = min(v['first'],day)
                        v['last'] = max(v['last'],day)
                    hits = [i for a,b,i in windows[identity] if a<=day<=b]
                    require(len(hits)<=1,'ambiguous fiscal link')
                    if hits:
                        period['expanded' if topic[tag] in ADDITIONS else 'prior'] += 1
                        matched.add(hits[0])
    require(population==619069 and period['prior']==14526,'prior clinical coverage')
    for k,v in summary.items():
        v['providers'] = len(v['providers'])
        if k in base['selected'] and k!='any_selected_tag':
            require(v==base['selected'][k],'prior topic changed')
    require(set(summary)==set(topic)|set(fields)|{'any_selected_tag'},'unobserved group')
    if source:
        require(sha(source)==old.pins.ARCHIVE_PIN,'original October ZIP')
        with ZipFile(source) as archive:
            _,dictionary = old.ops.member(archive,'tagd-9999')
            require(set(topic)<={a+b for a,b,_,d,_ in dictionary if d},'missing dictionary tag')
            original = Counter()
            for family,(filename,pin,n) in old.pins.MEMBERS.items():
                raw = archive.read(filename)
                require(old.pins.digest(raw)==pin,'original member')
                reader = csv.DictReader(TextIOWrapper(BytesIO(raw),encoding='utf-8-sig',newline=''),strict=True)
                for i,r in enumerate(reader,1):
                    tag = r['Deficiency Prefix']+r['Deficiency Tag Number']
                    if tag in topic:
                        identity = (r['State'],r['CMS Certification Number (CCN)'])
                        original[identity,family,r['Survey Date'],tag,r['Scope Severity Code']] += 1
                require(i==n,'source row count')
            require(observed==original,'source observations missing, added or changed')
    oracle = ROOT/'scripts/check_system_research.mjs'
    require(sha(oracle)=='6d7b947a3131302fcc3895912e8274341bbfdf6878b9dc8b4097a318cb6d0227','existing export oracle')
    with TemporaryDirectory() as d:
        evidence = Path(d)/'expected.json'
        evidence.write_text(json.dumps({KEY:dict(evidence=dict(public_tag_review=dict(groups=fields,selected=summary)))}))
        result = json.loads(subprocess.check_output(['node',str(oracle),str(runtime/'product/product.js'),
                                                     str(runtime/'web'),str(evidence)],text=True))
        require(result['verifiedExportPositions']==summary['any_selected_tag']['rows'],'source export positions')
    return dict(source_replayed=bool(source),edition=old.pins.ARCHIVE_PIN,pack=old.pins.BASE_PIN,
                groups=fields,selected=summary,period=dict(period),reports=len(matched),coverage=result)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('runtime',type=Path)
    parser.add_argument('--source',type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.runtime,args.source),sort_keys=True))
