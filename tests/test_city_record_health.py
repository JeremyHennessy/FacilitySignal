from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from scripts import archive_city_record_health as c


class CityNotices(TestCase):
    def test_publication_keys(self):
        expected = c.policy()['titles']
        observed = []
        for i, (key, deadline) in enumerate(c.DEADLINES.items()):
            start='2026-03-16' if i==0 else '2026-06-26'
            row=[key,start,start,'Solicitation','Construction',None,deadline,None,expected[key],
                 'cooling_tower' if i==1 else '']
            observed.append(row)
        self.assertEqual(c.summarize(observed)['verified_notices'],3)
        with TemporaryDirectory() as d:
            path=Path(d)/'notices.sqlite3'
            c.write_db(path,observed)
        for altered in [observed[:-1],observed+observed[:1]]:
            with self.assertRaises(ValueError):
                c.summarize(altered)
        observed[1][6]=observed[2][6]
        with self.assertRaises(ValueError):
            c.summarize(observed)

    def test_title_scope(self):
        self.assertEqual(c.features('Installation of upper and lower cooling towers'),'cooling_tower')
        self.assertEqual(c.features('Water treatment and HVAC improvements'),'water,ventilation')
        self.assertEqual(c.features('Street pavement works'),'')
        self.assertRaises(ValueError,c.main,{})
