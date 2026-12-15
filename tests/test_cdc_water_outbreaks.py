from unittest import TestCase
from scripts import archive_cdc_water_outbreaks as c


class Outbreaks(TestCase):
    def test_published_scope(self):
        rule = c.policy()
        self.assertEqual(len(rule['dictionary']),8)
        self.assertEqual(set(rule['dictionary']),set(c.COLUMNS[1:]))
        self.assertEqual(c.identity_hash(),c.metadata('test')['sha256'])
        self.assertEqual(c.storage.prefix_for(c.KEY,c.identity_hash()).split('/')[-1],c.identity_hash())
        with self.assertRaises(ValueError):
            c.summarize([])

    def test_status(self):
        f = c.source.classify
        self.assertEqual(f('Legionella pneumophila','Confirmed'),'confirmed')
        self.assertEqual(f('X; Legionella sp.','Confirmed; Suspected'),'suspected')
        self.assertEqual(f('Legionella; Y','Confirmed'),'unresolved')
        self.assertEqual(f('Legionella; Legionella pneumophila','Confirmed; Suspected'),'unresolved')
        self.assertIsNone(f('NonLegionella','Confirmed'))
        self.assertIsNone(f(None,None))
