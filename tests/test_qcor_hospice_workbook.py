import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import openpyxl

from scripts import qualify_qcor_hospice_workbook as q


class HospiceContractTests(unittest.TestCase):
    def links(self):
        return "".join(f'<a href="{v}">{k}</a>' for k,v in q.LINKS.items()).encode()

    def test_exact_publisher_links(self):
        self.assertEqual(q.resolve_links(self.links()),q.LINKS)
        with self.assertRaises(ValueError):
            q.resolve_links(self.links().replace(b"qcor.cms.gov",b"other.example",1))
        with self.assertRaises(ValueError):
            q.resolve_links(self.links()+b'<a href="/other.xlsx">Download all deficiencies in Excel</a>')

    def test_diagnose_path_encoding_without_admitting_new_destination(self):
        raw=self.links().replace(b"%20",b" ")
        diagnostic=q.diagnose_links(raw)
        self.assertTrue(all(v["canonical_exact"] for v in diagnostic.values()))
        self.assertTrue(all(not v["literal_exact"] for v in diagnostic.values()))
        self.assertIsNone(q.canonical_pinned_link(q.WORKBOOK+"?other=1"))
        self.assertIsNone(q.canonical_pinned_link(q.WORKBOOK.replace("qcor.cms.gov","other.example")))
        self.assertEqual(q.resolve_links(raw),q.LINKS)
        with self.assertRaises(ValueError):
            q.resolve_links(raw+b'<a href="/other.xlsx">Download all deficiencies in Excel</a>')

    def dictionary(self,path):
        with zipfile.ZipFile(path,"w") as z:
            z.writestr("word/document.xml",f'<w:document xmlns:w="{q.W[1:-1]}"><w:body>'
                       '<w:p><w:r><w:t>CCN: provider identifier</w:t></w:r></w:p>'
                       '<w:p><w:r><w:t>Survey Date: survey date</w:t></w:r></w:p>'
                       '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Tag Number</w:t></w:r></w:p></w:tc>'
                       '<w:tc><w:p><w:r><w:t>Tag identifier</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
                       '</w:body></w:document>')

    def test_schema_and_no_record_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)/"dictionary.docx";p=Path(tmp)/"data.xlsx"
            self.dictionary(d)
            b=openpyxl.Workbook();s=b.active
            s.append(["CCN","Survey Date","Tag Number","Facility Name","UNRECOGNIZED FIELD"])
            s.append(["010001","2025-01-01","L1234","PRIVATE NAME","PRIVATE TEXT"])
            s.append(["020002","2025-02-01",None,"PRIVATE NAME",None])
            b.save(p);b.close()
            a=q.inspect(p,d);sheet=a["worksheets"][0]
            self.assertEqual(a["status"],"SCHEMA_PROFILED")
            self.assertEqual(a["source_data_rows"],2)
            self.assertEqual(sheet["fields"][2]["shape_counts"],{"blank":1,"letter_numeric_code":1})
            self.assertTrue(sheet["fields"][4]["header_withheld"])
            self.assertIsNone(sheet["fields"][4]["header"])
            self.assertEqual(a["retained_row_level_records"],0)
            for v in ("010001","020002","L1234","PRIVATE NAME","PRIVATE TEXT","UNRECOGNIZED FIELD"):
                self.assertNotIn(v,json.dumps(a))

    def test_unknown_header_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)/"dictionary.docx";p=Path(tmp)/"data.xlsx"
            self.dictionary(d)
            b=openpyxl.Workbook();b.active.append(["PRIVATE NAME","PRIVATE TEXT"]);b.save(p);b.close()
            a=q.inspect(p,d)
            self.assertFalse(a["schema_profile_complete"])
            self.assertNotIn("PRIVATE",json.dumps(a))

    def test_extra_columns_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)/"dictionary.docx";p=Path(tmp)/"data.xlsx"
            self.dictionary(d)
            b=openpyxl.Workbook();s=b.active
            s.append(["CCN","Survey Date","Tag Number"])
            s.append(["010001","2025-01-01","L1234","PRIVATE TEXT"])
            b.save(p);b.close()
            a=q.inspect(p,d)
            self.assertFalse(a["schema_profile_complete"])
            self.assertEqual(a["worksheets"][0]["extra_column_rows"],1)
            self.assertNotIn("PRIVATE",json.dumps(a))

    def test_dictionary_rejects_active_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)/"dictionary.docx"
            self.dictionary(d)
            with zipfile.ZipFile(d,"a") as z:z.writestr("word/embeddings/payload.bin",b"x")
            with self.assertRaises(ValueError):q.dictionary_contract(d)
