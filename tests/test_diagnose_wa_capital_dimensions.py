import io
import unittest
import zipfile
from scripts import diagnose_wa_capital_dimensions as d
from scripts import probe_wa_nursing_capital_workbook as p

def fixture(xml,method=zipfile.ZIP_DEFLATED):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",compression=method) as z:
        z.writestr("xl/worksheets/sheet1.xml",xml)
    return b.getvalue()

class Dimensions(unittest.TestCase):
    def test_range_prefix(self):
        for method in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):
            raw=fixture(b'<worksheet><dimension ref="A1:XFD1048576"/><sheetData><row>PRIVATE</row></sheetData></worksheet>',method)
            m=d.inventory(raw,len(raw),exact=False)[0]
            result=d.inspect_member(lambda start,length:raw[start:start+length],m)
            self.assertEqual(result["max_row"],1048576)
            self.assertTrue(result["original_row_bound_exceeded"])
            self.assertTrue(result["original_column_bound_exceeded"])
            self.assertNotIn("PRIVATE",str(result))
    def test_absent_dimension(self):
        self.assertEqual(d.dimension(b"<worksheet><sheetData>PRIVATE"),{"declaration":"absent_before_sheet_data"})
    def test_incomplete_or_invalid(self):
        for raw in (b"<worksheet>",b'<dimension ref="B2:A1"/>',b'<dimension ref="XFE1"/>',b'<dimension ref="A1"/><dimension ref="B2"/>'):
            with self.assertRaises(p.ContractError):
                d.dimension(raw)
    def test_unsafe_inventory(self):
        raw=fixture(b'<dimension ref="A1"/>')
        with self.assertRaisesRegex(p.ContractError,"exact_zip_inventory"):
            d.inventory(raw,len(raw))
    def test_corrupt_local_header(self):
        raw=fixture(b'<dimension ref="A1"/>')
        m=d.inventory(raw,len(raw),exact=False)[0]
        with self.assertRaisesRegex(p.ContractError,"local_header"):
            d.inspect_member(lambda s,n:b"\0"*n,m)
