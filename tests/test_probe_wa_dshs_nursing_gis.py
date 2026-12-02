import unittest
from scripts.probe_wa_dshs_nursing_gis import qualify, ContractError, FIELDS, CURRENT, ARCHIVED, grouped

def meta(stamp=10):
    return {"id":1,"name":"Long Term Care Nursing Homes","geometryType":"esriGeometryPoint",
            "objectIdField":"OBJECTID","fields":[{"name":k,"type":v} for k,v in FIELDS.items()],
            "editingInfo":{"lastEditDate":stamp,"schemaLastEditDate":1,"dataLastEditDate":stamp}}

def group(typ, report, count):
    return {"attributes":{"nf_Loc_Type":typ,"Has_reports":report,"n":count}}

def fixture(changed=False, partition=False, groups=None):
    visited=[]
    def fetch(path, params):
        visited.append((path,params))
        if path=="":
            value=meta(11 if changed and len(visited)>1 else 10)
        elif "outStatistics" in params:
            value={"features":groups if groups is not None else [group("NF","Y",3),group("IM",None,1)]}
        else:
            value={"count":{CURRENT:4,ARCHIVED:2,"1=1":7 if partition else 6}[params["where"]]}
        return value,{"bytes":10,"sha256":"a"*64}
    return fetch,visited

class TestProbe(unittest.TestCase):
    def test_counts_and_no_rows(self):
        f,calls=fixture()
        result=qualify(f)
        self.assertEqual(result["counts"],{"current":4,"archived":2,"all":6})
        self.assertEqual(result["current_native_types"],{"NF":3,"IM":1})
        self.assertEqual(result["current_report_markers"],{"Y":3,"NULL":1})
        self.assertEqual(result["retained_rows"],0)
        self.assertEqual(len(calls),6)
        self.assertTrue(all(p.get("returnGeometry")=="false" for path,p in calls if path))
        self.assertTrue(all("outFields" not in p for _,p in calls))
    def test_edition_change(self):
        with self.assertRaisesRegex(ContractError,"edition_changed"):
            qualify(fixture(changed=True)[0])
    def test_partition(self):
        with self.assertRaisesRegex(ContractError,"archive_partition"):
            qualify(fixture(partition=True)[0])
    def test_group_mismatch(self):
        with self.assertRaisesRegex(ContractError,"group_reconciliation"):
            qualify(fixture(groups=[group("NF","Y",3)])[0])
    def test_duplicate_and_personal_data(self):
        with self.assertRaisesRegex(ContractError,"group_count"):
            grouped({"features":[group("NF","Y",1),group("NF","Y",2)]})
        bad=group("NF","Y",1)
        bad["attributes"]["nf_staff_first_name"]="PRIVATE"
        with self.assertRaisesRegex(ContractError,"group_fields"):
            grouped({"features":[bad]})
    def test_unknown_domain_and_truncation(self):
        with self.assertRaisesRegex(ContractError,"group_domain"):
            grouped({"features":[group("NF","UNKNOWN",1)]})
        with self.assertRaisesRegex(ContractError,"group_scope"):
            grouped({"features":[],"exceededTransferLimit":True})

if __name__=="__main__":
    unittest.main()
