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
            r.__enter__.return_value.geturl.return_value=url
            r.__enter__.return_value.read.return_value=b'checked'
            return r
        checksum=m.hashlib.sha256(b'checked').hexdigest()
        with patch.object(m,'CHARTS',{'national':('rate.json',checksum,'rate.csv',checksum)}),patch.object(m,'build_opener') as op:
            op.return_value.open.side_effect=response
            receipt=m.rates()
            self.assertEqual(receipt['status'],'same_pinned_bytes')
            self.assertEqual([a['status'] for a in receipt['assets']],['same_pinned_bytes']*2)
        self.assertEqual(calls,[m.w.cdc.URL+'rate.json',m.w.cdc.ROOT+'rate.csv'])

    def test_changed_asset_does_not_skip_later_assets(self):
        self.assert_cdc_completeness({
            ('national','chart'): b'changed document',
            ('jurisdictions','table'): b'different table',
        }, ['publisher_update','same_pinned_bytes','same_pinned_bytes','publisher_update'],
            'publisher_update')

    def test_incomplete_edition_stays_held_but_records_other_changes(self):
        from urllib.error import HTTPError
        from http.client import IncompleteRead
        self.assert_cdc_completeness({
            ('national','chart'): HTTPError('fixture',503,'do not retain this response',{},None),
            ('jurisdictions','chart'): b'new chart',
            ('jurisdictions','table'): IncompleteRead(b'secret partial body'),
        }, ['unverified','same_pinned_bytes','publisher_update','unverified'],'unverified')

    def test_wrong_origin_or_oversize_fails_closed_without_retry(self):
        self.assert_cdc_completeness({
            ('national','chart'): ('different origin', b'checked'),
            ('national','table'): b'x'*1000001,
            ('jurisdictions','chart'): b'',
        }, ['unverified','unverified','unverified','same_pinned_bytes'],'unverified')

    def assert_cdc_completeness(self, supplied, per_asset, status):
        from unittest.mock import MagicMock
        checksum=m.hashlib.sha256(b'checked').hexdigest()
        series=('national','jurisdictions')
        catalog={k:(k+'.json',checksum,k+'.csv',checksum) for k in series}
        wanted=[(k,kind) for k in series for kind in ('chart','table')]
        urls={(k,j): (m.w.cdc.URL+k+'.json' if j=='chart' else m.w.cdc.ROOT+k+'.csv') for k,j in wanted}
        calls=[]
        def response(url,timeout):
            calls.append(url)
            key=next(k for k,v in urls.items() if v==url)
            data=supplied.get(key,b'checked')
            r=MagicMock()
            entered=r.__enter__.return_value
            entered.status=200
            if isinstance(data,Exception):
                if isinstance(data,OSError):
                    raise data
                entered.read.side_effect=data
                entered.geturl.return_value=url
            else:
                final,body=data if isinstance(data,tuple) else (url,data)
                entered.geturl.return_value=final
                entered.read.return_value=body
            return r
        with patch.object(m,'CHARTS',catalog),patch.object(m,'build_opener') as op:
            op.return_value.open.side_effect=response
            receipt=m.rates()
        self.assertEqual(calls,[urls[k] for k in wanted])
        self.assertEqual(receipt['status'],status)
        self.assertEqual([(r['series'],r['asset']) for r in receipt['assets']],wanted)
        self.assertEqual([r['status'] for r in receipt['assets']],per_asset)
        self.assertEqual(receipt['changed_assets'],per_asset.count('publisher_update'))
        self.assertEqual(receipt['unverified_assets'],per_asset.count('unverified'))
        self.assertNotIn('do not retain this response',str(receipt))
        self.assertNotIn('secret partial body',str(receipt))

    def test_partial_cdc_review_keeps_receipt_without_publication(self):
        from tempfile import TemporaryDirectory
        cdc=dict(status='unverified',changed_assets=1,unverified_assets=1,
                 assets=[dict(status='publisher_update'),dict(status='unverified')])
        with TemporaryDirectory() as directory, patch.dict(m.os.environ,{},clear=True), \
                patch.object(m.gate,'policy'),patch.object(m.w,'scope',return_value={f'city-{i}':{} for i in range(13)}), \
                patch.object(m.p,'scope',return_value={'datasets':{}}), \
                patch.object(m,'city_status',return_value=dict(status='same_update_time')), \
                patch.object(m,'rates',return_value=cdc),patch.object(m,'published') as pub:
            output=m.Path(directory)/'receipt.json'
            with self.assertRaisesRegex(ValueError,'review held'):
                m.run(output,contract_only=True)
            pub.assert_not_called()
            report=m.json.loads(output.read_text())
            self.assertEqual(report['sources']['FS-187'],cdc)
            self.assertEqual(len(report['sources']),14)
            self.assertFalse(report['publication'])
            self.assertEqual(report['raw_rows'],0)
            self.assertEqual(report['azure_writes'],0)

    def test_same_industrial_permit_distinguishes_changed_fields_and_new_keys(self):
        fields=('request-1','application-1','type','active','date',None,'fuel',None,'0')
        first=('pair-1',fields)
        revised=('pair-1',(*fields[:3],'new status',*fields[4:8],None))
        moved=('pair-2',fields)
        detail=m.industrial_changes([first],[moved,revised])
        self.assertEqual(detail['matched_keys'],1)
        self.assertEqual(detail['new_keys'],1)
        self.assertEqual(detail['changed_fields'],dict(status=1,quantity=1))
        self.assertEqual(detail['changed_rows'],1)
        self.assertNotIn('application-1',str(detail))
        self.assertNotIn('new status',str(detail))
        removed=m.industrial_changes([first],[moved])
        self.assertEqual((removed['missing_keys'],removed['changed_rows']),(1,0))
        for invalid in [[first,first],[('pair-1',(None,*fields[1:]))]]:
            with self.assertRaises(ValueError):
                m.industrial_changes([first],invalid)


class FieldReview(unittest.TestCase):
    def test_repeated_tower_and_missingness(self):
        a=('building',('system','2020','1',None))
        b=('building',('system','2020','2','later'))
        c=('building',('system','2020','1','later'))
        result=m.field_differences('FS-094',[a,b],[b,c])
        self.assertEqual(result['differing_groups_by_field'],{'sampledates':1})
        self.assertEqual(result['changed_multirow_groups'],1)
        self.assertNotIn('later',str(result))
        self.assertEqual(m.field_differences('FS-094',[a,b],[b,a])['changed_equal_size_groups'],0)
        d=('building',('system','2020','2',None))
        self.assertEqual(m.field_differences('FS-094',[a,b],[c,d])['changed_combinations_only'],1)

    def test_unmatched_and_resized_groups(self):
        a=('building',('filing','01')+(None,)*7)
        missing=('building',('filing',None)+(None,)*7)
        result=m.field_differences('FS-192',[a,missing],[a,a])
        self.assertEqual(result['resized_groups'],1)
        self.assertEqual(result['missing_key_rows_before'],1)
        self.assertEqual(result['differing_groups_by_field'],{})
        boiler=('building',(None,)*6)
        self.assertEqual(m.field_differences('FS-191',[],[boiler])['current_only_groups'],1)
        self.assertRaises(ValueError,m.field_differences,'FS-191',[],[a])

    def test_elevators_grouped_at_building_only(self):
        a=('building',('PASSENGER','active','2024-02-01')+(None,)*6)
        b=('building',('PASSENGER','active','2024-02-01')+(None,)*5+('2026-10-01',))
        result=m.field_differences('FS-186',[a,a],[a,b])
        self.assertEqual(result['differing_groups_by_field'],{'periodic_latest_inspection':1})
        self.assertEqual(result['group_by'],['building_and_lot'])
        self.assertEqual(result['changed_multirow_groups'],1)
        self.assertNotIn('2026-10-01',str(result))

    def test_each_reviewed_schema(self):
        for source,keys in m.GROUP_FIELDS.items():
            with self.subTest(source=source):
                values=(m.projection if source in m.CITY_RECORDS else m.history).HEADERS[source]
                row=('parent',tuple('x' for _ in values))
                result=m.field_differences(source,[row,row],[row,row])
                self.assertEqual(result['shared_groups'],1)
                self.assertEqual(result['changed_equal_size_groups'],0)
                self.assertEqual(result['group_by'][0],'tax_lot' if source=='FS-189' else 'building_and_lot')
                if keys:
                    blank=('parent',(None,)+row[1][1:])
                    self.assertEqual(m.field_differences(source,[blank],[])['missing_key_rows_before'],1)

    def test_safe_failure_receipt(self):
        self.assertEqual(m.review_failure(ValueError('comparison width'))['check'],'comparison width')
        self.assertNotIn('secret',str(m.review_failure(ValueError('secret'))))

    def test_energy_publication_clock_is_edition_specific(self):
        rule=m.p.scope()['datasets']['FS-190']
        view=dict(rule['agency'],source='FS-190',dataset='5zyy-y8am',fields=rule['fields'],
                  rowsUpdatedAt=1797377541,publicationDate=1797378959)
        m.verify_comparison_view('FS-190',view,rule)
        self.assertEqual(rule['agency']['publicationDate'],1727798884)
        self.assertRaises(ValueError,m.p.verify_view,'FS-190',view,rule)
        for delta in [dict(publicationDate=1797378960),dict(rowsUpdatedAt=1797377542),
                      dict(attribution='other'),dict(licenseId='changed'),dict(fields=[])]:
            self.assertRaises(ValueError,m.verify_comparison_view,'FS-190',dict(view,**delta),rule)
