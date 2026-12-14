import unittest
from scripts.sdwis_medical_history import events


class MedicalHistory(unittest.TestCase):
    def test_one_to_many(self):
        base = ('2026Q1', 'AA0000001', '1', 'MR', 'N', '1/3/2020')
        rows = [base+('x','Formal'), base+('y','Resolving'),
                (*base[:2], '2', *base[3:], 'y','Resolving'),
                (base[0],'AA0000002',*base[2:],'x','Formal'), ('2024Q4',*base[1:],'','')]
        data = events('VIOLATIONS_ENFORCEMENT', rows, '2026Q1')
        self.assertEqual((data['distinct_keys'],data['enforcement_keys'],data['violation_enforcement_pairs']), (3,3,4))
        self.assertEqual(data['excluded'], {'different_quarter':1})
        self.assertEqual(data['distributions']['start_year'], {'2020':3})
        self.assertNotIn('AA000',str(data))

    def test_lcr_does_not_convert_missing_to_zero(self):
        a = ('2026Q1', 'AA0000001', '1')
        rows = [a+('7','PB90','0','E','MG/L'), a+('8','CU90','','L','MG/L')]
        data = events('LCR_SAMPLES', rows, '2026Q1')
        self.assertEqual(data['distributions']['measure_presence'], {'reported':1,'absent':1})

    def test_observation_pin_and_source_boundary(self):
        from scripts import archive_sdwis_medical as a
        with self.assertRaises(ValueError):
            a.check(b'{}')
        path = a.storage.prefix_for(a.KEY, a.SOURCE)
        self.assertEqual(a.storage.safe(path+'/complete.json'), path+'/complete.json')
        with self.assertRaises(ValueError):
            a.storage.safe(path+'/files/history.csv')
        with self.assertRaises(ValueError):
            a.main({'GITHUB_REF': 'refs/pull/1/merge'})
