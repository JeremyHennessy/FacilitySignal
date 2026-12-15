from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from scripts import archive_nyc_distribution_history as gate

h = gate.source


class DistributionHistory(TestCase):
    def test_edition(self):
        policy = gate.approved()
        self.assertEqual(h.water.scope()[h.ID]['selected'],list(h.FIELDS[1:]))
        self.assertEqual(sum(policy['monthly'].values()),policy['observations'])
        self.assertEqual(len(policy['monthly']),11)
        self.assertEqual(h.MONTHS[0],'2025-10')
        self.assertEqual(h.MONTHS[-1],'2026-08')
        gate.storage.prefix_for(gate.KEY,policy['source_sha256'])
        for month in ['2025-09','2026-09','2026-10']:
            with self.assertRaises(ValueError):
                h.path(month)
        with self.assertRaises(ValueError):
            h.path('2026-01',1)

    def test_private_fields_and_months(self):
        obj = dict(source_row='row-one',sampledatetime='2025-10-30T14:00:00.000',final='0')
        def validate(more):
            return list(h.records(h.water.encode([{**obj,**more}]),'2025-10',1))[0]
        self.assertEqual(validate({})[5],'0')
        self.assertIsNone(validate({})[6])
        for change in [dict(comments='no'),dict(site='no'),dict(sampledatetime='2026-09-01'),
                       dict(final=0),dict(source_row='../wrong')]:
            with self.assertRaises(ValueError):
                validate(change)

    def test_page_replay(self):
        view = h.water.scope()[h.ID].copy()
        for name in ['row_count','selected','url','scope']:
            view.pop(name,None)
        view['fields'] = [{k:v for k,v in c.items() if k!='use'} for c in view['fields']]
        view['metadata_sha256']='7'*64
        pages = [h.water.encode([dict(source_row='row-'+m,sampledatetime=m+'-01T00:00:00.000',
                                      final='< 0.4',units='µg/L')]) for m in h.MONTHS]
        with TemporaryDirectory() as tmp, patch.object(h,'view',return_value=view), \
             patch.object(h,'count',return_value=1), patch.object(h.water.city,'download',side_effect=pages):
            db = Path(tmp)/'projection.sqlite3'
            capture = h.collect(db)
            _,summary = h.replay(db,capture)
            self.assertEqual(summary['observations'],11)
            self.assertEqual(summary['missing']['borough'],11)
            gate.stage_months(db,summary['monthly'])
            manifest = gate.verify_months(db,summary['monthly'])
            self.assertEqual(len(manifest),11)
            self.assertFalse(any(m['held'] for m in manifest.values()))
            self.assertEqual(h.replay(db,capture)[1],summary)
            con = sqlite3.connect(db)
            raw, = con.execute('SELECT body FROM private_months WHERE month=?',('2026-03',)).fetchone()
            parsed=h.water.decode(raw)
            self.assertEqual(parsed['columns'],['row','sampledatetime','borough','sample_type','analyte',
                                                 'final','units','resultstatus'])
            self.assertEqual(parsed['rows'][0][5:7],['< 0.4','µg/L'])
            self.assertIsNone(parsed['rows'][0][2])
            con.execute("UPDATE private_months SET body=NULL WHERE month='2026-02'")
            con.commit()
            con.close()
            with self.assertRaisesRegex(ValueError,'monthly payload drift'):
                gate.verify_months(db,summary['monthly'])
            with self.assertRaises(ValueError):
                gate.check(db,capture)
            con=sqlite3.connect(db)
            con.execute("UPDATE measurements SET final='0' WHERE month='2025-12'")
            con.commit()
            con.close()
            with self.assertRaisesRegex(ValueError,'parity'):
                h.replay(db,capture)

    def test_unsafe_value_holds_the_whole_month_without_erasing_the_source(self):
        with TemporaryDirectory() as tmp, patch.object(h,'MONTHS',('2026-04',)):
            db=Path(tmp)/'projection.sqlite3'
            con=sqlite3.connect(db)
            con.execute('create table measurements(source_row text primary key,'+
                        ','.join(k+' TEXT' for k in h.FIELDS[1:])+',month text,offset_rows integer,position integer)')
            for i,field in enumerate(['12','<a>']):
                con.execute('INSERT INTO measurements VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
                            ('key-0'+str(i),'2026-04-02T01:02:00','never public','type','analyte',field,'u',
                             None,'never public',None,'2026-04',0,i+1))
            con.commit()
            monthly={'2026-04':2}
            gate.stage_months(db,monthly)
            self.assertEqual(gate.verify_months(db,monthly)['2026-04'],dict(rows=2,held=True,bytes=0,sha256=None))
            self.assertEqual(con.execute('SELECT count(*) FROM measurements').fetchone()[0],2)
            con.close()
