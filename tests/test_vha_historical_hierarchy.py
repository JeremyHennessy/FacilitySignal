import unittest
from scripts.qualify_vha_historical_hierarchy import analyze,EXTRACT,FIELDS
def row(i,s,p,date=EXTRACT):
    return dict(zip(FIELDS,(i,s,p,date)))
class VhaHistoricalTest(unittest.TestCase):
    def test_parent_and_missing(self):
        r=analyze([row(1,"123","123"),row(2,"123AB","123"),row(3,"456AB","456"),row(4,None,None)])
        self.assertEqual(r["distinct_valid_station_keys"],3)
        self.assertEqual(r["dispositions"]["unique_reported_parent_key_present"],1)
        self.assertEqual(r["dispositions"]["reported_parent_absent"],1)
        self.assertEqual(r["dispositions"]["invalid_or_missing_station"],1)
        self.assertEqual(r["confirmed_physical_links"],0)
    def test_duplicate_parent(self):
        r=analyze([row(1,"123","123"),row(2,"123","123"),row(3,"123AB","123")])
        self.assertEqual(r["repeated_station_keys"],1)
        self.assertEqual(r["dispositions"]["reported_parent_or_child_ambiguous"],1)
    def test_duplicate_oid_or_wrong_edition(self):
        with self.assertRaises(ValueError):analyze([row(1,"123","123"),row(1,"456","456")])
        with self.assertRaises(ValueError):analyze([row(1,"123","123",None)])
    def test_unexpected_column(self):
        with self.assertRaises(ValueError):analyze([{**row(1,"123","123"),"name":"not retained"}])
