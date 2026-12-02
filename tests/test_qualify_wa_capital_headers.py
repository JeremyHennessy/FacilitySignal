import hashlib
import unittest
from types import SimpleNamespace
from scripts import qualify_wa_capital_headers as q
from scripts import probe_wa_nursing_capital_workbook as p
import zlib

def row(indices=range(9),formula=False):
    cells="".join(f'<c r="{chr(65+i)}1" t="s">'+("<f>secret</f>" if formula else "")+f'<v>{i}</v></c>' for i in indices)
    return ('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1">'+cells).encode()

class HeaderTests(unittest.TestCase):
    def test_classification_and_nonretention(self):
        vals=["Facility Name","State License","CCN","Adjusted Age","Square Footage","Beds","private sentinel","unknown","unknown2"]
        results=q.classify(row(),vals)
        self.assertEqual(len(results),9)
        self.assertEqual(results[0]["recognized_category"],"facility_name")
        self.assertEqual(results[4]["recognized_category"],"square_footage")
        self.assertIsNone(results[6]["recognized_category"])
        self.assertNotIn("private sentinel",str(results))
        self.assertEqual(results[6]["normalized_sha256"],hashlib.sha256(b"private sentinel").hexdigest())
    def test_incomplete_header_and_formula(self):
        for raw in (row(range(8)),row(formula=True),row([1,2,3])):
            with self.assertRaises(p.ContractError):
                q.classify(raw,["x"]*9)
    def test_shared_string_crc(self):
        raw=b'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>Facility Name</t></si></sst>'
        obj=SimpleNamespace(compress_size=len(raw),file_size=len(raw),compress_type=0,CRC=zlib.crc32(raw))
        self.assertEqual(q.shared_strings(raw,obj),["Facility Name"])
        obj.CRC=0
        with self.assertRaises(p.ContractError):
            q.shared_strings(raw,obj)
