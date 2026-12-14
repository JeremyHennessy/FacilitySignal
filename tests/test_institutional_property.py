from copy import deepcopy
import unittest
from unittest.mock import patch

from scripts import institutional_property as p
from scripts import deliver_property_history as d
from test_deliver_hospital_periods import Memory


class Store(Memory):
    bind = d.Store.bind


A='1234567'
B='1234568'
LOT='1000100001'
KEYS=[A+'/'+LOT,B+'/'+LOT]


def records():
    return {
        'FS-188':[dict(bin=v,base_bbl=LOT,source_row='a'+v) for v in (A,B)],
        'FS-189':[dict(bbl=LOT+'.000',block='10',lot='1',borocode='1',source_row='parcel')],
        'FS-190':[dict(nyc_building_identification=A,nyc_borough_block_and_lot=LOT,report_year='2024',
                       number_of_buildings='1',source_row='energy',water_use_all_water_sources='0')],
        'FS-191':[dict(bin_number=B,source_row='boiler',defects_exist='false')],
        'FS-192':[dict(bin=A,bbl=LOT,source_row='permit')],
        'FS-193':[dict(bin=B,gis_bbl=LOT,source_row='electric')]
    }


class BuildingKeys(unittest.TestCase):
    def test_confirmed(self):
        data,counts=p.connect(KEYS,records())
        self.assertEqual(counts['qualified_building_lots'],2)
        self.assertEqual(counts['unique_tax_lots'],1)
        self.assertEqual(len(data['records']['FS-189']),1)
        self.assertEqual(counts['reported_fields']['FS-190']['water_use_all_water_sources'],1)
        self.assertEqual(data['records']['FS-191'][0][0],KEYS[1])
        self.assertEqual(counts['ownership_confirmed'],0)

    def test_ambiguous_or_inconsistent(self):
        for change in ('geometry','repeat','lot','components','no_parcels'):
            r=records()
            if change=='geometry':
                r['FS-188'][0]['base_bbl']='1000100002'
            if change=='repeat':
                r['FS-188'].append(dict(r['FS-188'][0],source_row='other'))
            if change=='lot':
                r['FS-189'].append(dict(r['FS-189'][0],source_row='other'))
            if change=='components':
                r['FS-189'][0]['lot']='2'
            if change=='no_parcels':
                del r['FS-189']
            data,counts=p.connect(KEYS,r)
            self.assertNotIn(KEYS[0],data['anchors'])
            self.assertEqual(counts['matched_rows']['FS-190'],0)
            self.assertEqual(counts['matched_rows']['FS-192'],0)

    def test_campus(self):
        r=records()
        r['FS-190'][0]['number_of_buildings']='2'
        r['FS-193'][0]['gis_bbl']=''
        r['FS-192'][0]['bbl']='1000100002'
        links,c=p.connect(KEYS,r)
        for source in ('FS-190','FS-192','FS-193'):
            self.assertFalse(links['records'][source])
            self.assertEqual(sum(c['withheld'][source].values()),1)

    def test_replay(self):
        policy=p.scope()
        def describe(k):
            rule=policy['datasets'][k]
            return dict(rule['agency'],dataset=rule['dataset'],source=k,fields=rule['fields'],
                        rowsUpdatedAt=rule['reviewed_at'],metadata_sha256='1'*64)
        def download(path,limit):
            source,=[k for k,code in p.nyc.SOURCES.items() if code in path]
            return p.encode(records()[source])
        key=p.encode(KEYS)
        with patch.object(p.nyc,'describe',describe),patch.object(p.city,'download',download):
            raw=p.build_archive(key)
        linked,summary=p.reconcile(raw,key)
        self.assertEqual(summary['qualified_building_lots'],2)
        self.assertFalse(summary['held'])
        with self.assertRaises(ValueError):
            p.reconcile(raw,p.encode(KEYS[:1]))
        store=Store()
        store.cohort=key
        store.writable=True
        proof,writes=d.publish(store,raw,'bootstrap-123-1','a'*40)
        self.assertEqual(writes,3)
        check=Store()
        check.cohort=key
        check.objects=store.objects
        check.bind(proof['source_sha256'])
        self.assertEqual(d.verify(check,proof['receipt_sha256']),proof)
        self.assertEqual(check.objects[check.reserved],linked)
        check.objects[check.reserved]=b'{}'
        with self.assertRaises(ValueError):
            d.verify(check)

    def test_omitted(self):
        with self.assertRaises(ValueError):
            p.check('FS-192',p.encode([dict(bin=A,source_row='x',owner_name='example')]),[A],set())
        for k,rule in p.scope()['datasets'].items():
            self.assertFalse(set(rule['selected'])&set(rule['omitted']))
            self.assertEqual(set(rule['selected']),{f['fieldName'] for f in rule['fields']})

    def test_derivative(self):
        from scripts import medical_property_projection as release
        scope=p.scope()
        base={'properties':{k:{} for k in KEYS},'sources':{},'definitions':{},'columns':{},'summary':{'records':{}}}
        scope['site_projection']=p.city.digest(p.encode(base))
        views={k:dict(view=dict(d['agency'],dataset=d['dataset'],source=k,fields=d['fields'],
                     rowsUpdatedAt=d['reviewed_at']),pages=[],finished='2026-12-14')
               for k,d in scope['datasets'].items()}
        doc,_=p.connect(KEYS,records())
        with patch.object(p,'scope',return_value=scope):
            raw,summary=release.evaluate(deepcopy(base),doc['records'],views)
            self.assertEqual(summary['verified_building_lots'],2)
            self.assertEqual(summary['unique_parcels'],1)
            self.assertFalse(set(release.HEADERS['FS-191'])&{'boiler_id','boiler_model','boiler_make'})
            derivative=p.decode(raw)
            self.assertEqual(len(derivative['parcels'][LOT]),1)
            self.assertNotIn('FS-189',derivative['properties'][KEYS[0]])
            self.assertIn('0',derivative['properties'][KEYS[0]]['FS-190'][0])
            doc['records']['FS-189']*=2
            with self.assertRaises(ValueError):
                release.evaluate(deepcopy(base),doc['records'],views)
