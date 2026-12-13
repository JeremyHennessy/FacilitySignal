# Read-only source qualification fixture, not a production ingestion or deployment script.
# Run from a folder containing the hash-pinned input files listed in the research receipt.
from collections import Counter, defaultdict
from datetime import datetime, date
from pathlib import Path
import csv, hashlib, json, re, unittest

CCN = re.compile(r"^[0-9]{2}[A-Z0-9][0-9]{3}$")
STATE = re.compile(r"^[A-Z]{2}$")

def parsed_dates(raw):
    if not re.fullmatch(r"[0-9]{2}/[0-9]{2}/[0-9]{4}", raw):
        raise ValueError("unsupported date")
    v = datetime.strptime(raw, "%m/%d/%Y").date()
    if v < date(2023, 1, 1):
        raise ValueError("too early")
    return v

def extract(row):
    if row['PROVIDER TYPE CODE'] != '00-24':
        return ('out_of_scope', ())
    st, new, dt, old = [row[k] for k in ("ENROLLMENT STATE", "CCN", "REH CONVERSION DATE", "CAH OR HOSPITAL CCN")]
    if row['REH CONVERSION FLAG'] != 'Y':
        return ('unconfirmed_flag', ())
    if not STATE.fullmatch(st) or st != row['STATE'] or not CCN.fullmatch(new):
        return ('unverified_successor_identity', ())
    if not dt and not old:
        return ('publisher_blank_date_and_predecessor', ())
    if not dt or not old:
        return ('publisher_incomplete_date_or_predecessor', ())
    try:
        if not re.fullmatch(r"[0-9]{6}", new):
            raise ValueError("unexpected successor")
        when = parsed_dates(dt)
        old_list = old.split('|')
        if any(not CCN.fullmatch(x) or x == new for x in old_list) or len(set(old_list)) != len(old_list):
            raise ValueError("unverified predecessor list")
    except ValueError:
        return ('unsupported_date_or_identifier', ())
    return ('verified_enrollment_lineage', tuple((st,o,new,when.isoformat()) for o in old_list))

class Tests(unittest.TestCase):
    def row(self,**kwargs):
        r={"PROVIDER TYPE CODE":"00-24","ENROLLMENT STATE":"AL","STATE":"AL","CCN":"010780","REH CONVERSION DATE":"02/10/2025","CAH OR HOSPITAL CCN":"010175|01Z175","REH CONVERSION FLAG":"Y"}
        return {**r,**kwargs}
    def test_many(self):
        k,e=extract(self.row())
        self.assertEqual(k,'verified_enrollment_lineage')
        self.assertEqual(e,(('AL','010175','010780','2025-02-10'),('AL','01Z175','010780','2025-02-10')))
    def test_blank(self):
        self.assertEqual(extract(self.row(**{'REH CONVERSION DATE':'','CAH OR HOSPITAL CCN':''})),('publisher_blank_date_and_predecessor',()))
    def test_nonreh(self):
        self.assertEqual(extract(self.row(**{'PROVIDER TYPE CODE':'00-85'})),('out_of_scope',()))
    def test_flag(self):
        self.assertEqual(extract(self.row(**{'REH CONVERSION FLAG':'N'})),('unconfirmed_flag',()))
    def test_state(self):
        self.assertEqual(extract(self.row(STATE='AR')),('unverified_successor_identity',()))
    def test_date(self):
        self.assertEqual(extract(self.row(**{'REH CONVERSION DATE':'02/30/2025'})),('unsupported_date_or_identifier',()))
    def test_wrong_delimiter(self):
        self.assertEqual(extract(self.row(**{'CAH OR HOSPITAL CCN':'010175,01Z175'})),('unsupported_date_or_identifier',()))
    def test_dedup_no_silent_accept(self):
        self.assertEqual(extract(self.row(**{'CAH OR HOSPITAL CCN':'010175|010175'})),('unsupported_date_or_identifier',()))
    def test_leading_zero(self):
        self.assertEqual(extract(self.row(**{'CAH OR HOSPITAL CCN':'10175'})),('unsupported_date_or_identifier',()))
    def test_self(self):
        self.assertEqual(extract(self.row(**{'CAH OR HOSPITAL CCN':'010780'})),('unsupported_date_or_identifier',()))

def read(p, historical=False):
    with Path(p).open(encoding='utf-8-sig', errors='surrogateescape' if historical else 'strict', newline='') as f:
        reader=csv.DictReader(f)
        return reader.fieldnames, list(reader)

def main():
    headers,rows=read('enrollment-nov.csv')
    assert len(headers)==39 and len(set(headers))==39 and len(rows)==9120
    acc=Counter()
    edges=[]
    successors=set()
    statecount=set()
    for row in rows:
        k,items=extract(row); acc[k]+=1
        if k!='out_of_scope':
            successors.add((row['ENROLLMENT STATE'],row['CCN']))
            statecount.add(row['ENROLLMENT STATE'])
        edges.extend(items)
    assert len(edges)==len(set(edges))
    d=json.loads(Path('hospital-pinned.json').read_text())
    ids={(r['state'],r['ccn']) for r in d['records']}
    assert len(ids)==d['row_count']
    hist=json.loads(Path('archive-manifest.json').read_text())
    reports={}
    examples=[]
    for month,item in hist.items():
        a,b=item['temporal'][0]['startDate'],item['temporal'][0]['endDate']
        local=Path('enrollment-'+month+'.csv')
        assert hashlib.sha256(local.read_bytes()).hexdigest()==item['sha256']
        _,h=read(local, historical=True); old=defaultdict(list)
        non_ascii_ids=0
        for r in h:
            if any(not r[k].isascii() and r[k] for k in ('ENROLLMENT STATE','STATE','CCN','PROVIDER TYPE CODE')):
                non_ascii_ids+=1
        assert non_ascii_ids==0, 'non-ascii in relevant historical fields'
        try:
            local.read_bytes().decode('utf-8-sig'); strict_utf8=True
        except UnicodeDecodeError:
            strict_utf8=False
        for r in h:
            if r['ENROLLMENT STATE']==r['STATE'] and r['PROVIDER TYPE CODE'] in ('00-09','00-85'):
                old[(r['ENROLLMENT STATE'],r['CCN'])].append(r)
        # This edition is evaluated only for the immediately next *calendar month*;
        # distinct publication and data periods are preserved.
        nxt=(int(month[:4])+int(month[5:]=='12'),int(month[5:])%12+1)
        select=[e for e in edges if e[3].startswith(f"{nxt[0]:04d}-{nxt[1]:02d}") and b<e[3]]
        match=[(s,o,n,t) for s,o,n,t in select if (s,o) in old]
        reports[month]={'publication_modified':item['modified'],'source_temporal_start':a,'source_temporal_end':b,'source_rows':len(h),'strict_utf8':strict_utf8,'considered':len(select),'exact_same_state_old_ccn_matches':len(match),'distinct_successors_matched':len({(s,n) for s,o,n,t in match}),'ambiguous_duplicate_membership':sum(len(old[(s,o)])>1 for s,o,n,t in match),'numeric_match':sum(o.isdigit() for s,o,n,t in match),'alphanumeric_match':sum(not o.isdigit() for s,o,n,t in match),'aggregate_source_sha256':item['sha256'],'source_url':item['url'],'source_identifier':item['identifier']}
        if month=='2025-01':
            examples=[{'state':s,'old_ccn':o,'new_ccn':n,'enrollment_date':t,'successor_directory_match':(s,n) in ids,'one_old_enrollment_match':len(old[(s,o)])==1} for s,o,n,t in match if s=='AL' and o=='010175' and n=='010780']
    q={'source_rows':len(rows),'columns':len(headers),'source_types':dict(Counter(row['PROVIDER TYPE CODE'] for row in rows)),'enrollment_snapshot_sha256':hashlib.sha256(Path('enrollment-nov.csv').read_bytes()).hexdigest(),'states_with_reh_rows':len(statecount),'classification':dict(acc),'edge_associations':len(edges),'unique_old_state_ccn':len({(st,o) for st,o,n,d in edges}),'predecessor_alphanumeric':sum(not o.isdigit() for st,o,n,d in edges),'successors_with_multiple_predecessor_ids':sum(n>1 for n in Counter((s,v) for s,o,v,t in edges).values()),'dated_baseline_directory_successors':len({(s,n) for s,o,n,t in edges if (s,n) in ids}),'directory_successors_all':len(successors&ids),'directory_predecessor_edges':sum((s,o) in ids for s,o,n,t in edges),'directory_both_endpoints_edges':sum((s,o) in ids and (s,n) in ids for s,o,n,t in edges),'directory_release':d['release'],'directory_provider_rows':len(ids),'directory_sha256':hashlib.sha256(Path('hospital-pinned.json').read_bytes()).hexdigest(),'earliest_reported_enrollment_approval':min(e[3] for e in edges),'latest_reported_enrollment_approval':max(e[3] for e in edges),'historical_spot_reconciliation':reports,'public_example':examples}
    Path('qualification-receipt.json').write_text(json.dumps(q,sort_keys=True,indent=2)+'\n')
    print(json.dumps(q,sort_keys=True,indent=2))

if __name__=='__main__':
    tests=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not tests.wasSuccessful(): raise SystemExit(1)
    main()
