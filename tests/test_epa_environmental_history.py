from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from contextlib import closing

from scripts import epa_environmental_history as history


class RegistryTest(TestCase):
    def test_receipts_and_directory_pins(self):
        ledger,pins=history.metadata()
        self.assertEqual(len(pins),10)
        self.assertEqual(pins['echo']['observations'],14073)
        self.assertEqual(pins['epa-frs']['observations'],420)
        self.assertEqual(history.frs.load_directory()[2]['eligible'],28415)

    def test_two_sided_ambiguity_and_absence(self):
        pairs=[('r1',('hospital','CA','000001')),('r2',('hospital','CA','000002')),
               ('r2',('nursing','CA','000002')),('r3',('hospital','CA','000003')),
               ('r4',('hospital','CA','000003')),('r5',('hospital','CA','000005'))]
        registry={n for n,k in pairs}
        with TemporaryDirectory() as d:
            primary=Path(d)/'parent.sqlite3'
            other=Path(d)/'history.sqlite3'
            with closing(sqlite3.connect(primary)) as db:
                db.execute('CREATE TABLE provider_candidates (registry_id,dataset,provider_state,ccn)')
                db.executemany('INSERT INTO provider_candidates VALUES(?,?,?,?)',[(k,*p) for k,p in pairs])
                db.commit()
            with closing(sqlite3.connect(other)) as db:
                db.execute('CREATE TABLE emissions (registry_id,program,reporting_year,year_state)')
                db.executemany('INSERT INTO emissions VALUES(?,?,?,?)',[(k,'EIS','2022','reported') for k in ('r1','r1','r2','r4')])
                db.commit()
            with closing(history.readonly(primary)) as db:
                db.execute('PRAGMA query_only=ON')
                db.execute('ATTACH DATABASE ? AS historical',(other.as_uri()+'?mode=ro',))
                rows=history.buckets(db)
                with self.assertRaises(sqlite3.OperationalError):
                    db.execute('DELETE FROM historical.emissions')
        series,bands,matched=history.link(registry,pairs,rows)
        self.assertEqual(len(series),3)
        self.assertEqual(len(matched),4)
        self.assertEqual(bands['ambiguous_candidate']['rows'],2)
        self.assertEqual(bands['ambiguous_candidate']['without_observations'],1)
        self.assertEqual(bands['one_to_one_candidate']['rows'],2)
        self.assertEqual(bands['one_to_one_candidate']['without_observations'],1)
        with self.assertRaises(ValueError):
            history.link(registry,pairs,rows+[('outside',None,'EIS','2021','reported',1)])
        with self.assertRaises(ValueError):
            history.link(registry,pairs+pairs[:1],rows)
        with self.assertRaises(ValueError):
            history.link(registry,pairs,[('r2','one_to_one_candidate','EIS','2021','reported',1)])
