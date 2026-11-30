import csv
import io
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
import openpyxl
from scripts import archive_hrsa_fixed_sites as h, azure_source_archive as storage

HEADER=list(h.FIELDS)+[h.STATUS,"Site Telephone Number","Health Center Organization Street Address","Geocoding Artifact Address Primary X Coordinate"]
def record(**kw):
    row=dict.fromkeys(HEADER,"")
    row.update({"BPHC Assigned Number":"B-001","BHCMIS Organization Identification Number":"00123","Site Name":"PUBLIC CLINIC","Site Address":"100 Main Street","Site City":"Albany","Site State Abbreviation":"NY","Site Postal Code":"00123","Health Center Location Type Description":"Permanent","Health Center Service Delivery Site Location Setting Description":"Freestanding","Operating Hours per Week":"40","Site Status Description":"Active","Site Telephone Number":"EXCLUDED CONTACT","Health Center Organization Street Address":"EXCLUDED MAILING","Geocoding Artifact Address Primary X Coordinate":"999"})
    row.update(kw);return row
def data(rows,header=HEADER):
    s=io.StringIO();w=csv.writer(s);w.writerow(header)
    for r in rows:w.writerow([r[k] for k in HEADER])
    return s.getvalue().encode()
def metadata(conflict=False,domain_conflict=False):
    b=openpyxl.Workbook();s=b.active;s.append(["Field Name","A","B","Definition","C","D","E","Type","F","G","Domain"])
    for f in h.FIELDS:s.append([f,None,None,"Definition of "+f,None,None,None,"Text",None,None,"Literal"])
    if conflict:s.append(["Site Name",None,None,"Conflicting definition",None,None,None,"Text",None,None,"Literal"])
    if domain_conflict:s.append(["BPHC Assigned Number",None,None,"Definition of BPHC Assigned Number",None,None,None,"Text",None,None,"Other"])
    b.create_sheet("Other").append(["field","definition"])
    f=io.BytesIO();b.save(f);b.close();return f.getvalue()
class HRSAFixedSitesTests(unittest.TestCase):
    def test_dictionary_conflicts_and_literal_domain(self):
        self.assertEqual(len(h.field_definitions(metadata())),len(h.FIELDS))
        with self.assertRaises(ValueError):h.field_definitions(metadata(conflict=True))
        self.assertEqual(h.field_definitions(metadata(domain_conflict=True))["BPHC Assigned Number"]["domain_status"],"conflicting")
    def test_projection_excludes_suppressed_sensitive_mobile_and_unknown(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"p.sqlite3"
            rows=[record(),record(**{"BPHC Assigned Number":"B-002","Site Name":"PROTECTED SHELTER","Site Address":"","Site Postal Code":""}),
                  record(**{"BPHC Assigned Number":"B-003","Health Center Service Delivery Site Location Setting Description":"Co-located with Domestic Violence Shelter"}),
                  record(**{"BPHC Assigned Number":"B-004","Health Center Location Type Description":"Mobile"}),
                  record(**{"BPHC Assigned Number":"B-005","Site Postal Code":"unrecognized"}),
                  record(**{"BPHC Assigned Number":"B-006","Health Center Location Type Description":"Seasonal"})]
            s=h.project(data(rows,HEADER+[""]),h.field_definitions(metadata()),p,HEADER)
            self.assertEqual(s["input_rows"],6);self.assertEqual(s["stored_rows"],2)
            self.assertEqual(s["fixed_location_types"],{"permanent":1,"seasonal":1})
            with closing(sqlite3.connect(p)) as db:
                self.assertEqual(db.execute("SELECT site_id,site_postal FROM sites ORDER BY source_ordinal").fetchall(),[("B-001","00123"),("B-006","00123")])
            for excluded in (b"PROTECTED SHELTER",b"B-002",b"B-003",b"B-004",b"B-005",b"EXCLUDED CONTACT",b"EXCLUDED MAILING"):
                self.assertNotIn(excluded,p.read_bytes())
    def test_duplicate_and_schema_drift_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);m=h.field_definitions(metadata())
            with self.assertRaisesRegex(ValueError,"duplicate"):h.project(data([record(),record()]),m,p/"a.sqlite3",HEADER)
            with self.assertRaisesRegex(ValueError,"schema drift"):h.project(data([record()],HEADER[:-1]),m,p/"b.sqlite3",HEADER)
    def test_private_allowlist(self):
        p=storage.prefix_for(h.KEY,"a"*64)
        self.assertEqual(storage.safe(p+"/files/projection.sqlite3"),p+"/files/projection.sqlite3")
        with self.assertRaises(ValueError):storage.safe(p+"/files/source.csv")
