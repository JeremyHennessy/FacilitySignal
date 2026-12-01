import unittest
from scripts.archive_acres_registry_membership import ITEM,FIELDS,WHERE,scan,summarize

A="000000000001"; B="000000000002"
class Fixture:
    def __init__(self,mode="normal"):
        self.mode=mode;self.ids_calls=0;self.calls=[]
    def __call__(self,path,params):
        self.calls.append((path,params))
        if path=="":return {"serviceItemId":ITEM,"tables":[],"layers":[{"id":0}]}
        if path=="/0":
            return {"id":0,"name":"FRS_INTERESTS_ACRES","objectIdField":"OBJECTID","maxRecordCount":2,"editingInfo":{"lastEditDate":1,"dataLastEditDate":1},"fields":[{"name":k,"type":"esriFieldTypeOID" if k=="OBJECTID" else "esriFieldTypeString"} for k in FIELDS]}
        assert params["where"]==WHERE
        if "returnCountOnly" in params:return {"count":4}
        if "returnIdsOnly" in params:
            self.ids_calls+=1
            return {"objectIdFieldName":"OBJECTID","objectIds":[1,2,3,5 if self.mode=="drift" and self.ids_calls>1 else 4]}
        assert params["returnGeometry"]=="false" and params["outFields"]==",".join(FIELDS)
        ids=[int(x) for x in params["objectIds"].split(",")]
        rows=[{"attributes":{"OBJECTID":i,"REGISTRY_ID":A if i<3 else B,"PGM_SYS_ACRNM":"ACRES" if i!=4 else "OTHER","PUBLIC_IND":"Y"}} for i in ids]
        if self.mode=="truncated":rows.pop()
        if self.mode=="nonpublic":rows[0]["attributes"]["PUBLIC_IND"]="N"
        if self.mode=="extra":rows[0]["attributes"]["PRIMARY_NAME"]="do not collect"
        return {"features":rows[::-1]}
class TestMembership(unittest.TestCase):
    def test_exact_parent_membership(self):
        f=Fixture();counts,receipt=scan(f,{A})
        self.assertEqual(dict(counts),{A:2})
        self.assertEqual(receipt["public_y_features_screened"],4)
        self.assertEqual(receipt["dispositions"],{"matched_public_program_features":2,"outside_pinned_institutional_registry":1,"other_or_missing_program":1})
        self.assertTrue(all(A not in str(p) for _,p in f.calls))
        self.assertEqual(summarize(sorted(counts.items()))["confirmed_property_links"],0)
    def test_fail_closed(self):
        for mode in ("drift","truncated","nonpublic","extra"):
            with self.subTest(mode=mode),self.assertRaises(ValueError):
                scan(Fixture(mode),{A})
    def test_no_match(self):
        counts,receipt=scan(Fixture(),set())
        self.assertFalse(counts);self.assertEqual(receipt["public_y_features_screened"],4)
        self.assertEqual(summarize([])["stored_rows"],0)
    def test_reject_duplicates_invalid_rows(self):
        for rows in ([(A,1),(A,2)],[(A,0)],[("x",1)],[(A,True)]):
            with self.assertRaises(ValueError):summarize(rows)
    def test_no_retry(self):
        calls=[]
        def denied(path,params):
            calls.append(path)
            raise PermissionError("denied")
        with self.assertRaises(PermissionError):scan(denied,{A})
        self.assertEqual(calls,[""])
