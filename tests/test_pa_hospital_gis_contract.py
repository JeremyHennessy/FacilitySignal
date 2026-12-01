import unittest
from scripts.qualify_pa_hospital_gis import FIELDS, TYPES, contract, profile

class TestPaHospitalGIS(unittest.TestCase):
    def test_contract(self):
        meta = {"name":"DOH Hospitals 202511","geometryType":"esriGeometryPoint","fields":[{"name":k,"type":v} for k,v in zip(FIELDS,TYPES)]}
        self.assertEqual(len(contract(meta)),5)
        meta["name"]="other"
        with self.assertRaises(ValueError): contract(meta)

    def test_native_domains_and_no_inferred_precision(self):
        def row(i, key, certainty, lat, lon):
            return {"attributes":dict(zip(FIELDS,(i,key,certainty,lat,lon)))}
        rows = [row(1,"001","00",40,-76),row(2,"001","01",40,-76),row(3,None,"other",None,None)]
        result = profile(3,[1,2,3],{"features":rows})
        self.assertEqual(result["distinct_nonblank_id_literals"],1)
        self.assertEqual(result["certainty_counts"],{"00":1,"01":1,"unqualified":1})
        self.assertEqual(result["missing_id_observations"],1)
        self.assertNotIn("001",str(result))
        with self.assertRaises(ValueError): profile(3,[1,2,4],{"features":rows})
        with self.assertRaises(ValueError): profile(3,[1,2,3],{"features":rows,"exceededTransferLimit":True})
        rows[0]["attributes"]["EXEC_NAME"]="not allowed"
        with self.assertRaises(ValueError): profile(3,[1,2,3],{"features":rows})

if __name__ == "__main__":
    unittest.main()
