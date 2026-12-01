import hashlib,io,json,unittest
from openpyxl import Workbook
from scripts.archive_nc_dhsr_acute_licensure import sheet_rows

class NCPrivateFixture(unittest.TestCase):
    def test_explicit_site_not_facility_address_and_exclusion(self):
        headers=["License Number","Facility Name","Site Address","Site City","Site State","Site Zip","Provider Number","Facility Address","General Beds","CEO Name"]
        b=Workbook();s=b.active;s.append(headers)
        s.append(["H001","Hospital A","100 Example Road","Example","NC","01234","012345","PO Box 9",0,"PERSON_A"])
        s.append(["H002","Detention Hospital","2 Example Road","Example","NC","12345","123456","PRIVATE",4,"PERSON_B"])
        s.append(["H003","Hospital C","PO Box 10","Example","NC","12345","123456","PRIVATE",4,"PERSON_C"])
        buf=io.BytesIO();b.save(buf);b.close();raw=buf.getvalue()
        contract=(hashlib.sha256(raw).hexdigest(),1,2,4,4,10,(3,8))
        schema={"license":1,"name":2,"site":3,"city":4,"state":5,"postal":6,"provider":7,
                "header_sha256":hashlib.sha256(json.dumps(headers,ensure_ascii=True,separators=(",",":")).encode()).hexdigest()}
        rows,cap,counts=sheet_rows(raw,"hospital",contract,schema,{9:"general beds"})
        self.assertEqual(counts,{"retained":1,"excluded_sensitive_setting":1,"excluded_site_shape":1})
        self.assertEqual(rows[0],("hospital",2,"H001","100 Example Road","Example","NC","01234","012345","six_digit_source_literal"))
        self.assertEqual(cap,[("hospital",2,9,"general beds","0","integer")])
        for private in ("PERSON_A","PERSON_B","PERSON_C","PO Box 9","Hospital A","PRIVATE"):
            self.assertNotIn(private,str((rows,cap,counts)))
        with self.assertRaises(ValueError):sheet_rows(raw,"hospital",("0"*64,*contract[1:]),schema,{9:"general beds"})
