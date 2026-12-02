import io
import unittest
import zipfile
from openpyxl import Workbook
from scripts import probe_wa_nursing_capital_workbook as p

def workbook():
    b=io.BytesIO()
    w=Workbook()
    w.active.title="PRIVATE_TEST_SHEET"
    w.active.append(["Facility Name","Adjusted Age","Square Footage"])
    w.active.append(["PRIVATE_TEST_VALUE",21,1200])
    w.save(b)
    w.close()
    return b.getvalue()

class TestCapitalWorkbook(unittest.TestCase):
    def test_safe_structure(self):
        a=p.inspect(workbook())
        self.assertEqual(a["status"],"PASS_STRUCTURE_ONLY")
        self.assertEqual(a["sheets"][0]["nonempty_rows"],2)
        self.assertEqual([x["category"] for x in a["sheets"][0]["recognized_header_markers"]],["facility_name","adjusted_age","square_footage"])
        self.assertNotIn("PRIVATE_TEST",str(a))
        self.assertEqual(a["retained_source_values"],0)
    def test_bad_zip(self):
        with self.assertRaises(p.ContractError):
            p.inspect(b"not zip")
    def test_traversal(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:
            z.writestr("../escape.xml","x")
        with self.assertRaisesRegex(p.ContractError,"zip_member"):
            p.inspect(b.getvalue())
    def test_external(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:
            z.writestr("xl/externalLinks/a.xml","x")
        with self.assertRaisesRegex(p.ContractError,"active_or_external_content"):
            p.inspect(b.getvalue())
    def test_validator(self):
        with self.assertRaisesRegex(p.ContractError,"no_stability_validator"):
            p.headers_pin({})
        self.assertEqual(p.headers_pin({"ETag":"a","Content-Length":"10"}),("a",None,"10"))
    def test_dimension(self):
        b=io.BytesIO()
        w=Workbook()
        w.active.cell(p.MAX_ROWS+1,1,"x")
        w.save(b)
        w.close()
        with self.assertRaisesRegex(p.ContractError,"dimension_bound"):
            p.inspect(b.getvalue())

    def test_exact_publisher_edition(self):
        from unittest.mock import patch
        import hashlib
        def d(value):
            return hashlib.sha256(value.encode()).hexdigest()
        with patch.object(p, "PIN_ETAG_SHA256", d("etag")), patch.object(p, "PIN_MODIFIED_SHA256", d("modified")), patch.object(p, "MAX_BYTES", 123):
            p.check_exact_edition(("etag", "modified", "123"))
            p.check_exact_edition(("etag", "modified", None), require_length=False)
            for bad in (("etag", "modified", "122"), ("etag", "modified", "124"), ("changed", "modified", "123"), ("etag", "changed", "123"), ("etag", "modified", None), (None, "modified", "123")):
                with self.assertRaisesRegex(p.ContractError, "exact_edition_pin"):
                    p.check_exact_edition(bad)

    def test_exact_archive_inventory(self):
        from unittest.mock import patch
        raw=workbook()
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            members=z.infolist()
        expanded=sum(x.file_size for x in members)
        compressed=sum(x.compress_size for x in members)
        with patch.object(p,"PIN_ARCHIVE_MEMBERS",len(members)), patch.object(p,"MAX_EXPANDED",expanded), patch.object(p,"PIN_COMPRESSED_MEMBER_BYTES",compressed):
            self.assertEqual(p.inspect(raw,exact_archive=True)["status"],"PASS_STRUCTURE_ONLY")
        with self.assertRaisesRegex(p.ContractError,"exact_zip_inventory"):
            p.inspect(raw,exact_archive=True)
