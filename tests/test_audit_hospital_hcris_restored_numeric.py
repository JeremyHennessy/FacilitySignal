import hashlib, json, sqlite3, tempfile, unittest
from collections import Counter
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from scripts import audit_hospital_hcris_restored_numeric as a

class Replay(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.restored=self.root/'restore'; self.restored.mkdir()
        self.companion=self.root/'web/hcris-capacity/hospital.json'; self.companion.parent.mkdir(parents=True)
        self.ids=[f'TEST{i:05}' for i in range(6113)]
        self.companion.write_text(json.dumps({'records':[{'report_key':k,'measures':{'available_beds_at_period_end':12 if i==0 else None}} for i,k in enumerate(self.ids[:3561])]}))
        names=['Number of Beds']+[f'Measure {i}' for i in range(1,9)]
        self.measures={name:{'coordinate':[f'W{i:06}','00100','00100'],'archive_duplicate_coordinate_report_keys':0,'qualification':'matched_report_parity_supported','archive_coordinate_rows':0,'archive_report_keys_with_coordinate':0} for i,name in enumerate(names)}
        cells=[]
        for i,k in enumerate(self.ids):
            cells.append((k,'OTHER00','00100','00100','1','positive'))
        for i,name in enumerate(names):
            vals=[(self.ids[0],'12','positive')] if i==0 else [(self.ids[0],'12.5','positive'),(self.ids[1],'-2','negative'),(self.ids[2],'0','zero'),(self.ids[3],'','blank')]
            for k,v,s in vals: cells.append((k,*self.measures[name]['coordinate'],v,s))
            self.measures[name]['archive_coordinate_rows']=self.measures[name]['archive_report_keys_with_coordinate']=len(vals)
        self.total=len(cells); counts=Counter(c[0] for c in cells)
        self.parent={'key':a.PARENT,'source_sha256':a.SOURCE}
        self.db(self.parent, 'CREATE TABLE reports(source_year TEXT,report_key TEXT,numeric_rows INTEGER)', 'INSERT INTO reports VALUES(?,?,?)',[('2024',k,counts[k]) for k in self.ids])
        self.parts=[]
        for i in range(7):
            lo=i*self.total//7; hi=(i+1)*self.total//7
            p={'key':a.PARENT.replace('-index','-numeric-')+str(i),'source_sha256':a.SOURCE,'ordinal_start':lo+1,'ordinal_end':hi,'observations':hi-lo,'parent_database_sha256':self.parent['files'][0]['sha256']}
            self.db(p,'CREATE TABLE numeric_cells(source_year TEXT,ordinal INTEGER,report_key TEXT,worksheet TEXT,line TEXT,col TEXT,value_text TEXT,value_state TEXT)','INSERT INTO numeric_cells VALUES(?,?,?,?,?,?,?,?)',[('2024',j+1,*cells[j]) for j in range(lo,hi)])
            self.parts.append(p)
        self.inv={'receipts':[self.parent,*self.parts]}; self.cross={'forms':{'hospital':{'archive_source_sha256':a.SOURCE,'measures':self.measures}}}
    def path(self,p): return self.restored/p['key']/'projection.sqlite3'
    def repin(self,p):
        path=self.path(p); p['files']=[{'path':'projection.sqlite3','bytes':path.stat().st_size,'sha256':a.digest(path)}]
    def db(self,p,ddl,sql,rows):
        path=self.path(p); path.parent.mkdir();
        with closing(sqlite3.connect(path)) as d, d: d.execute(ddl); d.executemany(sql,rows)
        self.repin(p)
    def mutate(self,p,sql,params=(),repin=True):
        with closing(sqlite3.connect(self.path(p))) as d, d: d.execute(sql,params)
        if repin: self.repin(p)
    def run_audit(self):
        original_digest=a.digest
        def fixture_digest(path):
            return '48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5' if path==self.companion else original_digest(path)
        def fixture_json(path,blob): return self.inv if 'inventory' in path.name else self.cross
        with patch.object(a,'ROOT',self.root),patch.object(a,'TOTAL',self.total),patch.object(a,'digest',side_effect=fixture_digest),patch.object(a,'pinned_json',side_effect=fixture_json): return a.audit(self.restored)
    def test_positive(self):
        before=[a.digest(self.path(p)) for p in self.inv['receipts']]; r=self.run_audit()
        self.assertEqual(r['numeric_rows'],self.total); self.assertEqual(r['capacity_parity_reports'],3561)
        self.assertEqual(r['measures']['Measure 1']['eligible_value_states'],{'positive':1,'negative':1,'zero':1,'blank':1,'absent':3557})
        self.assertEqual(r['measures']['Number of Beds']['eligible_value_states'],{'positive':1,'absent':3560})
        for key in ['monetary_scale_qualified','public_serving','native_accepted','row_level_output_retained']: self.assertIs(r[key],False)
        self.assertEqual(before,[a.digest(self.path(p)) for p in self.inv['receipts']])
    def test_byte_pin(self):
        self.mutate(self.parts[0],"UPDATE numeric_cells SET value_text='2' WHERE ordinal=1",repin=False)
        with self.assertRaisesRegex(ValueError,'pin mismatch'): self.run_audit()
    def test_sidecar(self):
        Path(str(self.path(self.parts[0]))+'-wal').touch()
        with self.assertRaisesRegex(ValueError,'sidecar'): self.run_audit()
    def test_lineage(self):
        self.parts[0]['source_sha256']='bad'
        with self.assertRaisesRegex(ValueError,'archive lineage'): self.run_audit()
    def test_plan(self):
        self.parts[0]['ordinal_start']=2
        with self.assertRaisesRegex(ValueError,'ordinal plan'): self.run_audit()
    def test_ordinals(self):
        self.mutate(self.parts[0],'UPDATE numeric_cells SET ordinal=2 WHERE ordinal=1')
        with self.assertRaisesRegex(ValueError,'ordinal coverage'): self.run_audit()
    def test_year(self):
        self.mutate(self.parts[0],"UPDATE numeric_cells SET source_year='2023' WHERE ordinal=1")
        with self.assertRaisesRegex(ValueError,'numeric source year'): self.run_audit()
    def test_parent_counts(self):
        self.mutate(self.parts[0],'UPDATE numeric_cells SET report_key=? WHERE ordinal=1',(self.ids[1],))
        with self.assertRaisesRegex(ValueError,'parent reconciliation'): self.run_audit()
    def test_coordinate_duplicate(self):
        self.mutate(self.parts[0],"UPDATE numeric_cells SET worksheet='W000000' WHERE ordinal=1")
        with self.assertRaisesRegex(ValueError,'duplicate or unresolved'): self.run_audit()
    def test_value_state(self):
        self.mutate(self.parts[-1],"UPDATE numeric_cells SET value_state='negative' WHERE worksheet='W000000'")
        with self.assertRaisesRegex(ValueError,'value state mismatch'): self.run_audit()
    def test_capacity(self):
        self.mutate(self.parts[-1],"UPDATE numeric_cells SET value_text='13' WHERE worksheet='W000000'")
        with self.assertRaisesRegex(ValueError,'capacity parity'): self.run_audit()
    def test_crosswalk_count(self):
        self.measures['Measure 1']['archive_coordinate_rows']+=1
        with self.assertRaisesRegex(ValueError,'crosswalk coordinate count'): self.run_audit()
    def test_git_blob_pin(self):
        p=self.root/'pin.json'; p.write_bytes(b'{}'); pin=hashlib.sha1(b'blob 2\0{}').hexdigest(); self.assertEqual(a.pinned_json(p,pin),{})
        p.write_bytes(b'[]')
        with self.assertRaisesRegex(ValueError,'JSON pin mismatch'): a.pinned_json(p,pin)
    def test_state_syntax(self):
        for v in ['NaN','1e6',' 12','1,000']:
            with self.subTest(v=v),self.assertRaisesRegex(ValueError,'value syntax'): a.state(v)
    def test_readonly(self):
        with closing(a.open_db(self.restored,self.parent)) as d:
            with self.assertRaisesRegex(sqlite3.OperationalError,'readonly'): d.execute('DELETE FROM reports')

if __name__=='__main__': unittest.main(verbosity=2)
