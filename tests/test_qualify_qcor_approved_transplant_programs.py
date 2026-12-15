import tempfile
import unittest
from pathlib import Path
import openpyxl

from scripts import qualify_qcor_approved_transplant_programs as m


class ApprovedTransplantContractTests(unittest.TestCase):
    def fixture(self, rows):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        path = Path(td.name) / "source.xlsx"
        w = openpyxl.Workbook()
        for row in rows:
            w.active.append(row)
        w.save(path)
        w.close()
        return path

    def test_exact_publisher_anchor(self):
        tag = '<a href="/SecFile/Approved_Transplant_Programs_20261002.xlsx">Approved Transplant Program List</a>'
        self.assertEqual(m.resolve(tag), m.URL)
        for x in (tag.replace("20261002", "20261101"), tag.replace("/SecFile/", "https://evil.example/SecFile/"),
                  tag + tag.replace("20261002", "20261101"), ""):
            with self.assertRaises(ValueError):
                m.resolve(x)

    def test_generic_ccn_never_inferred(self):
        q = m.inspect(self.fixture([["Hospital Name", "State", "CCN", "Organ"],
                                    ["Fixture Private Name", "AL", "019801", "Heart"]]))
        self.assertEqual(q["sheets"][0]["disposition"], "no_unique_explicit_host_transplant_state_header")
        self.assertEqual(q["confirmed_host_relationships"], 0)
        self.assertNotIn("Fixture Private Name", str(q))
        self.assertNotIn("019801", str(q))

    def test_explicit_pair_scope_and_ambiguity(self):
        q = m.inspect(self.fixture([["State", "Hospital CCN", "Transplant CCN", "Hospital Name"],
                                    ["AL", "010001", "019801", "Private name"],
                                    ["AL", "010002", "019801", "Other private"],
                                    ["AL", "020001", "019802", "Mismatch"],
                                    ["AL", "019803", "019803", "Wrong namespace"]]))
        self.assertEqual(q["pair_shape_counts"], {"explicit_pair_shape_candidate": 2, "prefix_state_conflict": 1,
                                                  "identical_namespaces": 1})
        self.assertEqual(q["multiple_reported_host_context_shape_keys"], 1)
        self.assertEqual(q["confirmed_host_relationships"], 0)
        self.assertFalse(q["public_promotion"])
        self.assertNotIn("019801", str(q))
        self.assertNotIn("Private name", str(q))

    def test_header_ambiguity_not_accepted(self):
        q = m.inspect(self.fixture([["State", "Hospital CCN", "Hospital CCN", "Transplant CCN"],
                                    ["AL", "010001", "010002", "019801"]]))
        self.assertEqual(q["pair_shape_counts"], {})
        self.assertEqual(q["sheets"][0]["disposition"], "no_unique_explicit_host_transplant_state_header")


if __name__ == "__main__":
    unittest.main()
