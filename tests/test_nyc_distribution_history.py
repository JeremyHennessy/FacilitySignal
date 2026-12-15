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
            with self.assertRaises(ValueError):
                gate.check(db,capture)
            con=sqlite3.connect(db)
            con.execute("UPDATE measurements SET final='0' WHERE month='2025-12'")
            con.commit()
            con.close()
            with self.assertRaisesRegex(ValueError,'parity'):
                h.replay(db,capture)
