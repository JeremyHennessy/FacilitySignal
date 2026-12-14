import unittest
from unittest.mock import patch
from scripts import building_evidence_changes as m


class BuildingChanges(unittest.TestCase):
    def test_row_replacement_preserves_multiplicity_and_missingness(self):
        a=('k',('1','0'))
        b=('k',('1',None))
        before=[a,a,b,('other',('1',None))]
        now=[a,b,b,('third',('1',None))]
        self.assertEqual(m.compare(before,now),dict(prior_rows=4,current_rows=4,unchanged=2,previously_only=2,
                        currently_only=2,affected_keys=3))

    def test_no_duplicate_parcel_counts(self):
        doc={'parcels':{'tax':[['row1','tax','2']]},'properties':{
            'a/tax':{'FS-094':[['id1','a'],['id2','a'] ]},'b/tax':{}}}
        self.assertEqual(list(m.prior_rows(doc,'FS-189')),[('tax',('tax','2'))])
        self.assertEqual(list(m.prior_rows(doc,'FS-094')),[('a/tax',('a',))]*2)

    def test_unchanged_and_older_editions(self):
        source='FS-094'
        rule=m.w.scope()[source]
        doc={'sources':{source:dict(rows_updated_utc=m.datetime.fromtimestamp(rule['rowsUpdatedAt'],m.timezone.utc).isoformat())}}
        with patch.object(m.w,'metadata'),patch.object(m.w.city,'describe',return_value=rule),patch.object(m,'property_rows') as rows:
            self.assertEqual(m.city_status(source,rule,doc)['status'],'same_update_time')
            rows.assert_not_called()
        with patch.object(m.w,'metadata'),patch.object(m.w.city,'describe',return_value=dict(rule,rowsUpdatedAt=1)):
            with self.assertRaises(ValueError):
                m.city_status(source,rule,doc)

    def test_new_edition_keeps_old_keys_and_has_no_user_data(self):
        doc={'properties':{'1234567/1000100001':{'FS-188':[['item']]}},'parcels':{}}
        source='FS-191'
        views={'metadata_sha256':'a'*64,'rowsUpdatedAt':123}
        rows=[dict(source_row='new',bin_number='1234567',defects_exist='false',boiler_model='private')]
        with patch.object(m.w.city,'download',return_value=m.w.encode(rows)),patch.object(m.p.nyc,'describe',return_value=views):
            data=list(m.property_rows(doc,source,{},views))
        self.assertEqual(data[0][0],'1234567/1000100001')
        self.assertNotIn('private',str(data))
        self.assertIn('false',data[0][1])

    def test_chart_and_data_locations(self):
        from unittest.mock import MagicMock
        calls=[]
        def response(url,timeout):
            calls.append(url)
            r=MagicMock()
            r.__enter__.return_value.status=200
            r.__enter__.return_value.read.return_value=b'checked'
            return r
        checksum=m.hashlib.sha256(b'checked').hexdigest()
        with patch.object(m,'CHARTS',{'national':('rate.json',checksum,'rate.csv',checksum)}),patch.object(m,'build_opener') as op:
            op.return_value.open.side_effect=response
            self.assertEqual(m.rates()['status'],'same_pinned_bytes')
        self.assertEqual(calls,[m.w.cdc.URL+'rate.json',m.w.cdc.ROOT+'rate.csv'])
