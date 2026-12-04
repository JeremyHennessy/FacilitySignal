import tempfile
import unittest
from pathlib import Path
import openpyxl
from scripts import qualify_qcor_four_remaining_fields as m


class FourSourceTests(unittest.TestCase):
    def fixture(self, family, rows, header=None):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        path = Path(td.name) / "source.xlsx"
        w = openpyxl.Workbook()
        w.active.append(header or m.HEADERS[family])
        for row in rows:
            w.active.append(row)
        w.save(path)
        w.close()
        return path

    def row(self, family, ident=None, **kw):
        keys = {"fqhc":"A01234","xray":"01X0009808","prtf":"01L003","corf":"014509"}
        row = [ident or keys[family], "Private name", "Private address", "Private city", "AL",
               "00000", "Region", "EVENT1", "2026-01-01", "Recertification",
               "E0043", "Private description", "Standard"] + ["Private narrative"] * (len(m.HEADERS[family])-13)
        for k,v in kw.items():
            row[int(k[1:])] = v
        return row

    def test_exact_prior_pins(self):
        for family, n in (("fqhc",875),("xray",751),("prtf",3458),("corf",1104)):
            self.assertEqual(m.prior(family)["source_observations"],n)

    def test_exact_link_allowlist(self):
        for family in m.SPECS:
            endpoint = "/" + m.SPECS[family][2]
            caption = "Download full " + m.LABELS[family] + " 2567 dataset (Excel/XLSX)"
            tag = lambda href: '<a href="' + href + '">' + caption + '</a>'
            self.assertEqual(m.resolve(family,tag(endpoint)),m.BASE.rstrip("/") + endpoint)
            for invalid in ("https://evil.example"+endpoint,endpoint+"?x=1","/downloadASC2567"):
                with self.assertRaises(ValueError):
                    m.resolve(family,tag(invalid))

    def test_full_field_counts_and_no_private_values(self):
        for family in m.SPECS:
            rows = [self.row(family),self.row(family,c10="E0000",c12="Memo"),
                    self.row(family,c9="Unknown private text",c12="N/A")]
            a = m.qualify(family,self.fixture(family,rows))
            self.assertEqual(a["source_observations"],3)
            self.assertEqual(a["enriched_row_kinds"],{"nonmemo_tag":1,"memo":1,"unresolved_tag_kind":1})
            self.assertEqual(a["field_presence"]["survey_type"],{"retained":2,"null":1})
            self.assertEqual(a["unqualified_literal_counts"],{"survey_type":1})
            self.assertEqual(len(a["projected_fields"]),13)
            self.assertFalse(a["public_promotion"])
            for v in ("Private name","Private address","Private city","Private description","Private narrative","Unknown private text"):
                self.assertNotIn(v,str(a))

    def test_separate_namespace_and_header_fail_closed(self):
        for family,bad in (("xray","010001"),("xray","01C0009808"),("fqhc","01X0009808")):
            with self.assertRaises(ValueError):
                m.qualify(family,self.fixture(family,[self.row(family,bad)]))
        with self.assertRaises(ValueError):
            m.qualify("prtf",self.fixture("prtf",[self.row("prtf")],m.HEADERS["corf"]))


if __name__=="__main__":
    unittest.main()
