import json
import unittest
from scripts import federal_award_markets as m


class FederalMarkets(unittest.TestCase):
    def test_original_editions(self):
        for k,pin in m.metadata().items():
            proof=json.loads((m.inv.ROOT/'research'/('usaspending_'+k+'_contract_archive_20261130.json')).read_bytes())
            receipt=proof['receipt']
            self.assertEqual(pin['observations'],receipt['summary']['stored_rows'])
            self.assertEqual(receipt['publisher']['identity']['selected_fields'],m.original.FIELDS)
            self.assertEqual(receipt['publisher']['identity']['filter'],m.original.filters(k,'2026-10-01','2026-10-31'))
            self.assertEqual(receipt['files'],pin['files'])

    def test_do_not_merge_codes_or_infer_regions(self):
        def row(i,v,s='CA',country='USA',industry='238220'):
            return (str(i),'private','private','private','private',None,None,v,None,s,country,industry,'H123')
        data=[row(1,'12.45'),row(2,'-0.10'),row(3,'0','NY','CA'),row(4,None),row(5,'17.01',None,None,None)]
        doc=m.markets(data)
        self.assertEqual(doc['industries']['238220'],dict(count=4,reported=3,sum_of_reported_award_amounts_usd='12.35'))
        self.assertIsNone(doc['industries']['unreported']['sum_of_reported_award_amounts_usd'])
        self.assertEqual(doc['region_counts'],{'CA':3,'unassigned':2})
        self.assertEqual(doc['selected_industry_regions'],{'238220':{'CA':3,'unassigned':1}})
        self.assertEqual(doc['product_service_codes'],{'H123':5})
        self.assertEqual(doc['amount_states'],dict(positive=2,negative=1,missing=1,zero=1))
        self.assertNotIn('private',json.dumps(doc))
        with self.assertRaises(ValueError):
            m.markets(data+[data[0]])
        with self.assertRaises(ValueError):
            m.markets([row(0,'NaN')])
