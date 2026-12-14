"""Guard source identities, missing facts, partial publication and immutable replay."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from scripts import institutional_water as w
from scripts import deliver_institutional_water as d
from test_deliver_hospital_periods import Memory


class Fake(Memory):
    bind = d.Store.bind


class InstitutionalWater(unittest.TestCase):
    def test_keys(self):
        key = w.property_key
        self.assertEqual(key(dict(bin='1234567.0', bbl='1000100001.0'),'FS-182'),'1234567/1000100001')
        for value in ('', '0','1000000','0000000','1234567.5','123456','12345678','3234567'):
            self.assertEqual(key(dict(bin=value,bbl='1000100001'),'FS-094'),'')
        for lot in ('1','1000000001','1000010000','1000100001.3','10001000011'):
            self.assertEqual(key(dict(bin='1234567', bbl=lot),'FS-095'),'')
        self.assertEqual(key(dict(bin='1234567',borough='Manhattan',block='10',lot='1'),'FS-185'),
                         '1234567/1000100001')
        self.assertIsNone(w.address('PO BOX 445','10001'))
        self.assertNotEqual(w.address('4 WEST ST','10001'),w.address('4 WEST ST SUITE 2','10001'))

    def test_scope_and_drift(self):
        scope = w.scope()
        self.assertEqual(sum(len(d['fields']) for d in scope.values()),159)
        self.assertEqual(sum(len(d['selected']) for d in scope.values()),102)
        for name, spec in scope.items():
            self.assertFalse(set(spec['selected']) & {'citation_text','comments','ownername','device_number'})
            view = self.view(spec)
            w.metadata(name,view,spec)
            view['fields'][0]['description'] = 'changed'
            with self.assertRaises(ValueError):
                w.metadata(name,view,spec)
        self.assertIn('2026-09',w.soql.query('FS-184',['analyte'],0))
        self.assertNotIn('2026-09',w.soql.query('FS-183',['bin'],0))

    @staticmethod
    def view(spec):
        obj = deepcopy(spec)
        for key in ('selected','url','row_count','scope'):
            obj.pop(key)
        for col in obj['fields']:
            col.pop('use')
        return obj

    def test_scope_violations(self):
        base = {'source_row':'row-01'}
        for rows in ([base,base],[dict(base,citation_text='excluded')],[dict(base,bin=['1234567'])]):
            with self.assertRaises(ValueError):
                w.check_rows('FS-095', w.encode(rows), ['bin'], len(rows), set())
        with self.assertRaises(ValueError):
            w.check_rows('FS-184',w.encode([dict(base,sampledatetime='2026-08-21')]),['sampledatetime'],1,set())
        with self.assertRaises(ValueError):
            w.cdc.parse('national', b'Year,Incidence,Status\n2025,2.9,Observed\n')

    @staticmethod
    def source(source,policy):
        if source not in ('FS-182','FS-094','FS-095'):
            raise ValueError('held')
        row = dict(bin='1234567',bbl='1000100001',source_row='record-1')
        more = dict(row,source_row='record-2')
        if source=='FS-182':
            row.update(facgroup='HEALTH CARE',opname='Institution',facname='Facility')
            more.update(facgroup='HEALTH CARE',facname='Another facility')
        else:
            row.update(system_id='001')
            more.update(system_id='001',bbl='1000100002')
        with patch.object(w.city,'describe',return_value=InstitutionalWater.view(policy[source])), \
             patch.object(w,'count',return_value=2),patch.object(w.city,'download',return_value=w.encode([row,more])):
            return w.collect(source,policy)

    def test_evidence_replay_and_missing_fields(self):
        collect = w.collect
        def route(source,policy):
            with patch.object(w,'collect',collect):
                return self.source(source,policy)
        with patch.object(w,'collect',route):
            raw = w.build_archive()
        result,summary = w.reconcile(raw)
        self.assertEqual(summary['tower_results_with_same_property_and_registered_system'],1)
        self.assertEqual(summary['counts']['FS-094']['matched_rows_with_dates'],0)
        self.assertEqual(len(summary['held']),5)
        data = json.loads(result)
        self.assertEqual(len(data['properties']),1)
        prop = data['properties']['1234567/1000100001']
        self.assertEqual(len(prop['facilities']),2)
        self.assertEqual(len(prop['records']['FS-095']),1)
        self.assertIsNone(data['incidence'])
        self.assertFalse(summary['public_serving'])
        store = Fake()
        store.writable = True
        receipt,n = d.publish(store,raw,'bootstrap-1-1','a'*40)
        self.assertEqual(n,3)
        self.assertEqual(d.verify(store,receipt['receipt_sha256']),receipt)
        repeat = Fake()
        repeat.objects = store.objects
        self.assertEqual(d.publish(repeat,raw,'bootstrap-2-1','b'*40),(receipt,0))
        store.objects[store.reserved] = b'{}'
        with self.assertRaises(ValueError):
            d.verify(store)
        with self.assertRaises(ValueError):
            store.bind('a'*64)

    def test_main_guard(self):
        env = dict(GITHUB_REPOSITORY='JeremyHennessy/FacilitySignal',GITHUB_REF='refs/heads/main',
                   GITHUB_EVENT_NAME='push',GITHUB_WORKFLOW_REF=d.WORKFLOW,GITHUB_JOB='deliver',
                   GITHUB_RUN_ID='1001',GITHUB_RUN_ATTEMPT='1',GITHUB_SHA='f'*40)
        d.trusted(env)
        for key,value in (('GITHUB_JOB','test'),('GITHUB_EVENT_NAME','pull_request'),
                          ('GITHUB_WORKFLOW_REF','untrusted'),('GITHUB_RUN_ATTEMPT','2')):
            with self.assertRaises(ValueError):
                d.trusted(dict(env,**{key:value}))

    def test_limited_derived_scope(self):
        from scripts import water_projection as derived
        self.assertIsNone(derived.organization('Individual'))
        self.assertEqual(derived.organization('Example Medical Center'),'Example Medical Center')
        self.assertEqual(derived.clean('<0.02'),'<0.02')
        with self.assertRaises(ValueError):
            derived.clean('<script>')
        for name, fields in derived.HEADERS.items():
            self.assertTrue(set(fields)<=set(w.scope()[name]['selected']))
        self.assertNotIn('citation_text',derived.HEADERS['FS-095'])
        self.assertNotIn('sampleid',derived.HEADERS['FS-184'])
        self.assertNotIn('device_number',derived.HEADERS['FS-186'])
        self.assertNotIn('ownername',derived.HEADERS['FS-185'])
        self.assertNotIn(('MENTAL HEALTH','SUPPORT MENTAL HEALTH'),derived.CLASSES)
        with self.assertRaises(ValueError):
            derived.evaluate({'contract':w.PIN,'summary':{'held':['FS-094']}})
