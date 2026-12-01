import tempfile
import unittest
from pathlib import Path

from scripts import qualify_cms_hpt_public_fields as m


class HPTPublicFieldTests(unittest.TestCase):
    def fixture(self):
        names={"hospital":{"records":[{"name":"Example Hospital","address":"100 Main Street","city":"Example","state":"NY","ccn":"000001"}]}}
        d=m.hpt.directory_map(names)
        rows=[(1,"case-1","Example Hospital","100 Main Street","Example","NY","Warning Notice","07/08/2026"),
              (2,"case-1","Example Hospital","100 Main Street","Example","NY","CAP Request","07/13/2026"),
              (3,"case-2","Other Hospital","200 Main Street","Example","NY","CMP Notice","07/20/2026")]
        return rows,d,{"NY"}

    def test_preserve_case_actions_and_ambiguous_dates(self):
        rows,d,states=self.fixture()
        records,groups,s=m.project(rows,d,states,3)
        self.assertFalse(s["public_field_domain_exceptions"])
        self.assertEqual(s["distinct_nonblank_case_ids"],2)
        self.assertEqual(s["candidate_relationships"],2)
        self.assertEqual(records[0][8],"07/08/2026")
        self.assertIsNone(records[0][10])
        self.assertEqual(records[0][11],"ambiguous")
        self.assertEqual(records[1][10],"2026-07-13")
        self.assertEqual(records[2][-1],[])
        self.assertEqual(s["action_categories"]["CMP Notice"],1)

    def test_block_contact_control_and_unknown_state_without_emitting_values(self):
        rows,d,states=self.fixture()
        rows[0]=(1,"case-1","Private contact test@example.test","100 Main Street\nSuite 3","Example","XX","Warning Notice","07/08/2026")
        _,groups,s=m.project(rows,d,states,3)
        self.assertEqual(s["public_field_domain_exceptions"],{"hospital_name":1,"hospital_address":1,"state":1})
        self.assertNotIn("test@example.test",str(s))
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):m.write_pack(Path(td)/"candidate",{},groups,s)

    def test_name_exception_classification_does_not_relax_gate(self):
        fixtures = [
            ("Hospital @ Campus", ["at_sign_spaced"]),
            ("Hospital contact x@example.test", ["at_sign_other"]),
            ("Hospital\nCampus", ["layout_control"]),
            ("Hospital\u200bCampus", ["other_control"]),
            ("Hospital <Campus>", ["angle_bracket"]),
            ("Hospital fax: 555", ["contact_label"]),
            ("Hospital https://example.test", ["url_or_mailto"]),
        ]
        for value, reasons in fixtures:
            self.assertEqual(m.unsafe_text_reasons(value), reasons)
            self.assertTrue(m.unsafe_text(value))
        rows,d,states=self.fixture()
        rows[0]=(1,"case-1","Hospital @ Campus","100 Main Street","Example","NY","Warning Notice","07/08/2026")
        _,groups,s=m.project(rows,d,states,3)
        self.assertEqual(s["public_field_domain_exceptions"],{"hospital_name":1})
        self.assertEqual(s["hospital_name_exception_reasons"],{"at_sign_spaced":1})
        self.assertNotIn("Hospital @ Campus",str(s))

    def test_only_name_layout_whitespace_is_qualified_and_exact(self):
        rows,d,states=self.fixture()
        raw="Example\r\nHospital\tCampus"
        rows[0]=(1,"case-1",raw,"100 Main Street","Example","NY","Warning Notice","07/08/2026")
        records,groups,s=m.project(rows,d,states,3)
        self.assertEqual(s["hospital_name_layout_control_rows"],1)
        self.assertFalse(s["public_field_domain_exceptions"])
        self.assertEqual(records[0][3],raw)
        self.assertEqual(records[0][1],m.hpt.row_facts(tuple(rows[0][1:]),d)[0])
        meta={"source_sha256":"a"*64,"fields":m.FIELDS}
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"candidate"
            m.write_pack(p,meta,groups,s)
            self.assertEqual(m.verify_pack(p,meta,s,d,states,3)["source_rows"],3)
        for value in ("Hospital\ncontact x@example.test","Hospital\n<Campus>","Hospital\n\u200bCampus","Hospital\nhttps://example.test","Hospital\nphone: 555"):
            rows[0]=(1,"case-1",value,"100 Main Street","Example","NY","Warning Notice","07/08/2026")
            _,_,s=m.project(rows,d,states,3)
            self.assertEqual(s["public_field_domain_exceptions"],{"hospital_name":1})
            self.assertEqual(s["hospital_name_layout_control_rows"],0)
        rows[0]=(1,"case-1","Example Hospital","100 Main Street\nSuite 2","Example","NY","Warning Notice","07/08/2026")
        _,_,s=m.project(rows,d,states,3)
        self.assertEqual(s["public_field_domain_exceptions"],{"hospital_address":1})

    def test_independent_candidate_and_tamper(self):
        rows,d,states=self.fixture()
        _,groups,s=m.project(rows,d,states,3)
        meta={"source_sha256":"a"*64,"fields":m.FIELDS}
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"candidate"
            m.write_pack(p,meta,groups,s)
            self.assertEqual(m.verify_pack(p,meta,s,d,states,3)["source_rows"],3)
            (p/"shards/NY.json").write_text("{}")
            with self.assertRaises(ValueError):m.verify_pack(p,meta,s,d,states,3)


if __name__=="__main__":unittest.main()
