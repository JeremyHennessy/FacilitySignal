import csv
import io
import json
import unittest
from scripts import qualify_oig_leie_institutional as q

def fixture(*rows, header=q.HEADER):
    stream=io.StringIO(newline="")
    w=csv.writer(stream)
    w.writerow(header)
    for row in rows:
        w.writerow([row.get(k,"") for k in q.HEADER])
    return stream.getvalue().encode("utf-8")

def business(**extra):
    return {"BUSNAME":"SYNTHETIC HOSPITAL LLC","CITY":"EXAMPLE","STATE":"TX","EXCLTYPE":"1128A1","EXCLDATE":"20231001",**extra}

class TestProjection(unittest.TestCase):
    def test_scope(self):
        r=q.project(fixture(business(),business(FIRSTNAME="PERSON"),business(DOB="19800101"),
          business(BUSNAME="UNCLASSIFIED PRACTICE"),{"FIRSTNAME":"PERSON"},{}))
        self.assertEqual(r["source_rows"],6)
        self.assertEqual(r["candidate_rows"],1)
        self.assertEqual(r["row_dispositions"],{"legal_form_candidate":1,"person_or_mixed":2,"individual_marker":1,"unqualified_business":1,"no_business":1})
        self.assertNotIn("SYNTHETIC",json.dumps(r))
        self.assertNotIn("PERSON",json.dumps(r))
        self.assertEqual(r["retained_rows"],0)
        self.assertEqual(r["confirmed_provider_links"],0)
    def test_date_missingness(self):
        r=q.project(fixture(business(EXCLDATE="20230229",REINDATE="00000000",WAIVERDATE="20240229",WVRSTATE="XX")))
        self.assertEqual(r["field_dispositions"]["exclusion_date:unqualified"],1)
        self.assertEqual(r["field_dispositions"]["reinstatement_date:zero"],1)
        self.assertEqual(r["field_dispositions"]["waiver_date:valid"],1)
        self.assertEqual(r["field_dispositions"]["waiver_state:unqualified"],1)
    def test_provider_markers(self):
        r=q.project(fixture(business(NPI="1234567890"),business(NPI="0000000000",DOB="00000000")))
        self.assertEqual(r["candidate_rows"],1)
    def test_closed_header(self):
        with self.assertRaises(ValueError):
            q.project(fixture(business(),header=(*q.HEADER[:-1],"EXTRA")))
        with self.assertRaises(ValueError):
            q.project(fixture())
    def test_bad_row_width(self):
        with self.assertRaises(ValueError):
            q.project(fixture(business())+b"foo,bar\n")
    def test_digest_stability_and_occurrences(self):
        raw=fixture(business(),business())
        r=q.project(raw)
        self.assertEqual(r["candidate_rows"],2)
        self.assertEqual(r,q.project(raw))
        self.assertNotEqual(r["candidate_projection_sha256"],q.project(fixture(business()))["candidate_projection_sha256"])
    def test_index_pin(self):
        good=f'<p>{q.UPDATE}</p><a href="{q.CSV_PATH}">{q.EDITION}</a>'.encode()
        self.assertEqual(q.index_pin(good)["url"],"https://oig.hhs.gov"+q.CSV_PATH)
        for bad in (good.replace(b"10-2026 Updated",b"11-2026 Updated"),
                    good.replace(b"11-10-2026",b"12-10-2026"),
                    good.replace(q.CSV_PATH.encode(),b"https://evil.example/UPDATED.csv"),
                    good+good):
            with self.assertRaises(ValueError):
                q.index_pin(bad)

if __name__=="__main__":
    unittest.main()
