import pathlib
import tempfile
import unittest
from scripts.qualify_wa_nursing_private_projection import project, summarize, write_and_read, ContractError

def feature(oid=1, typ="NF", lic=10, ccn="123456", report=None):
    return {"attributes":{"OBJECTID":oid,"nf_Loc_Type":typ,"nf_license_num":lic,"nf_fed_provider_num":ccn,"Has_reports":report}}

class ProjectionTests(unittest.TestCase):
    def test_roundtrip(self):
        rows=project({"features":[feature(),feature(2,"NF",11,None),feature(3,"IM",12,"other")]},{"123456":1},3)
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(write_and_read(rows,pathlib.Path(td)/"a.sqlite3"),summarize(rows))
        self.assertEqual(rows[2][3:5],(None,"other_format_omitted"))
        self.assertEqual(summarize(rows)["counts"]["single_directory_candidate"],1)
    def test_extra_field(self):
        f=feature()
        f["attributes"]["name"]="not allowed"
        with self.assertRaises(ContractError): project({"features":[f]}, {}, 1)
    def test_geometry(self):
        f=feature()
        f["geometry"]={}
        with self.assertRaises(ContractError): project({"features":[f]}, {}, 1)
    def test_duplicate_license(self):
        with self.assertRaises(ContractError): project({"features":[feature(),feature(2)]},{},2)
    def test_report_domain(self):
        with self.assertRaises(ContractError): project({"features":[feature(report="Y")]},{},1)
    def test_transfer_limit(self):
        with self.assertRaises(ContractError): project({"features":[feature()],"exceededTransferLimit":True},{},1)
    def test_missing_and_ambiguous(self):
        rows=project({"features":[feature(ccn=""),feature(2,lic=11,ccn="123456")]},{"123456":2},2)
        self.assertEqual(rows[0][4],"empty")
        self.assertEqual(rows[1][-1],"multiple_directory_candidates")
    def test_boolean_license(self):
        with self.assertRaises(ContractError): project({"features":[feature(lic=True)]},{},1)

if __name__=="__main__":
    unittest.main()
