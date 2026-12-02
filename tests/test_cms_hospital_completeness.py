import json
import tempfile
import unittest
from pathlib import Path
from scripts import archive_cms_hospital_general as h
from scripts import cms_hospital_catalog_register as c

class HospitalCompletenessTests(unittest.TestCase):
    def setUp(self):
        self.fields=json.loads(h.OVERLAY.read_bytes())["fields"]
        self.raw={f["field"]:"" for f in self.fields}
        self.raw.update({"Facility ID":"010001","Facility Name":"Synthetic Hospital","Address":"1 Test Street",
                         "City/Town":"Test City","State":"AL","ZIP Code":"00001",
                         "County/Parish":"Test","Telephone Number":"555-0100",
                         "Hospital Type":"Acute Care Hospitals","Hospital Ownership":"Test classification",
                         "Emergency Services":"Yes","Hospital overall rating":"5",
                         "Hospital overall rating footnote":"1, 2","MORT Group Measure Count":"8",
                         "Count of Facility MORT Measures":"Not Available"})
    def test_exact_source_pin(self):
        pin,fields=h.pins()
        self.assertEqual(len(fields),38)
        self.assertEqual(pin["sha256"],h.DIGEST)
    def test_source_literals_and_restricted_phone(self):
        values,present=h.project_values(self.raw,self.fields)
        self.assertTrue(present);self.assertIsNone(values[7])
        self.assertEqual(values[0],"010001")
        self.assertEqual(values[12:16],["5","1, 2","8","Not Available"])
        self.assertNotIn("555-0100",json.dumps(values))
        row=(1,"010001","AL",values,present)
        ident=h.identity(values,self.fields)
        directory={"source":"hospital","release":h.RELEASE,"row_count":1,"records":[dict(ident,capacity="")]}
        result=h.summarize([row],self.fields,directory,1,False)
        self.assertEqual(result["exact_literal_columns"],37)
        self.assertEqual(result["restricted_presence_columns"],1)
        self.assertEqual(result["official_rating_literal_counts"],{"5":1})
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"projection.sqlite3"
            h.write_db(db,[row],self.fields)
            self.assertEqual(h.read_db(db,self.fields),[row])
    def test_invalid_rating_and_free_text(self):
        for key,value in (("Hospital overall rating","0"),("Hospital overall rating footnote","free text"),("MORT Group Measure Count","unknown text")):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    h.project_values(dict(self.raw,**{key:value}),self.fields)
    def test_directory_mismatch_fails(self):
        values,present=h.project_values(self.raw,self.fields)
        ident=h.identity(values,self.fields)
        directory={"source":"hospital","release":h.RELEASE,"row_count":1,"records":[dict(ident,capacity="",state="AK")]}
        with self.assertRaises(ValueError):
            h.summarize([(1,"010001","AL",values,present)],self.fields,directory,1,False)
    def test_catalog_and_unknown_stages(self):
        a={"identifier":"xubh-q36u","title":"Hospital General Information","theme":["Hospitals"],
           "accessLevel":"public","released":"2026-11-12","distribution":[],
           "contactPoint":{"hasEmail":"not-retained@example.test"}}
        b=dict(a,identifier="abcd-1234",title="Hospital Measure")
        result=c.reconcile([a,b,dict(a,theme=["Other"])])
        self.assertEqual(result["dataset_count"],2)
        self.assertEqual([r["id"] for r in result["datasets"]],["abcd-1234","xubh-q36u"])
        self.assertTrue(all(r["application_accessible_rows"] is None for r in result["datasets"]))
        self.assertNotIn("not-retained",json.dumps(result))
        with self.assertRaises(ValueError):c.reconcile([a,a])

    def test_opaque_publisher_identifier(self):
        a={"identifier":"xubh-q36u","title":"Hospital General Information","theme":["Hospitals"]}
        b=dict(a,identifier="hospital-example-2026",title="Hospital example")
        self.assertEqual(c.reconcile([a,b])["dataset_count"],2)
        for invalid in ("../escape","a/b",""):
            with self.assertRaises(ValueError):c.reconcile([a,dict(b,identifier=invalid)])
