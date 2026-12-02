import io
import unittest
from scripts import qualify_wa_capital_sparse as q
from scripts import probe_wa_nursing_capital_workbook as p

def xml(cells,dim="A1:D3"):
    return io.BytesIO(f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><dimension ref="{dim}"/><sheetData>{cells}</sheetData></worksheet>'.encode())

class SparseTest(unittest.TestCase):
    def test_counts_and_privacy(self):
        cells='<row r="1"><c r="A1" t="inlineStr"><is><t>PRIVATE</t></is></c><c r="D1" s="1"/></row><row r="3"><c r="B3"><f>PRIVATE</f></c><c r="C3"><v>0</v></c></row>'
        r=q.sparse(xml(cells),3,4)
        self.assertEqual(r["serialized_cells"],4)
        self.assertEqual(r["populated_or_formula_cells"],3)
        self.assertEqual(r["blank_or_style_only_cells"],1)
        self.assertEqual(r["max_populated_column"],3)
        self.assertFalse(r["field_admission_permitted"])
        self.assertNotIn("PRIVATE",str(r))
    def test_duplicate_cell_and_wrong_row(self):
        for cells in ('<row r="1"><c r="A1"/><c r="A1"/></row>','<row r="1"><c r="A2"/></row>','<row r="1"><c r="E1"/></row>'):
            with self.assertRaises(p.ContractError):
                q.sparse(xml(cells),3,4)
    def test_dimension_drift(self):
        with self.assertRaisesRegex(p.ContractError,"exact_dimension_drift"):
            q.sparse(xml('<row r="1"><c r="A1"><v>1</v></c></row>',"A1:E3"),3,4)
    def test_outside_original_field_gate(self):
        r=q.sparse(xml('<row r="1"><c r="BM1"><v>0</v></c></row>',"A1:BM3"),3,65)
        self.assertEqual(r["populated_cells_beyond_original_column_bound"],1)
        self.assertFalse(r["field_admission_permitted"])
