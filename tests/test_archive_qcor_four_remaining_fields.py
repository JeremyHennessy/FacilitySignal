import tempfile
import unittest
from pathlib import Path

import openpyxl
from scripts import archive_qcor_four_remaining_fields as m
from scripts import qualify_qcor_four_remaining_fields as q


class FourExactArchives(unittest.TestCase):
    def fixture(self, family):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        root = Path(td.name)
        p = root / "source.xlsx"
        ident = {"fqhc":"A01234","xray":"01X0009808","prtf":"01L003","corf":"014509"}[family]
        w = openpyxl.Workbook()
        w.active.append(q.HEADERS[family])
        for event, day, typ, tag, kind in (("EVENT1","2026-01-01","Recertification","E0043","Standard"),
                                           ("EVENT2","2026-01-02","Unknown private text","E0000","Memo")):
            w.active.append([ident,"Private name","Private address","City","AL","00000","Region",
                             event,day,typ,tag,"Private description",kind]+["Private narrative"]*(len(q.HEADERS[family])-13))
        w.save(p)
        w.close()
        rows=[]
        expected=q.qualify(family,p,rows.append)
        return root,rows,expected

    def test_pinned_editions_distinct(self):
        for family,count,old in (("fqhc",880,875),("xray",753,751),("prtf",3467,3458),("corf",1104,1104)):
            x=m.proof(family)
            self.assertEqual(x["source_observations"],count)
            self.assertEqual(x["historical_archive"]["source_observations"],old)
            self.assertNotEqual(x["source"]["sha256"],x["historical_archive"]["sha256"])
            self.assertFalse(x["public_promotion"])
            self.assertTrue(m.storage.prefix_for(m.key_for(family),x["source"]["sha256"]).endswith(x["source"]["sha256"]))

    def test_independent_roundtrip_and_historical_multiset(self):
        for family in m.PINS:
            root,rows,expected=self.fixture(family)
            p=root/"projection.sqlite3"
            m.write(p,rows)
            back=m.read(p)
            self.assertEqual(back,rows)
            prior=m.reduced_rows(rows)[:1]
            out=m.summary(back,expected,prior,family)
            self.assertEqual(out["historical_reduced_comparison"]["exact_reduced_tuple_multiset_overlap"],1)
            self.assertEqual(out["historical_reduced_comparison"]["new_only_tuple_occurrences"],1)
            self.assertEqual(out["field_presence"]["survey_type"],{"retained":1,"null":1})
            self.assertFalse(out["public_promotion"])
            for value in ("Private name","Private address","Private description","Private narrative","Unknown private text"):
                self.assertNotIn(value,str(back))

    def test_changed_projection_rejected(self):
        _,rows,expected=self.fixture("xray")
        altered=list(rows)
        altered[0]=altered[0][:4]+("WA",)+altered[0][5:]
        with self.assertRaises(ValueError):
            m.validate(altered,expected,"xray")
        with self.assertRaises(ValueError):
            m.validate(rows,expected,"fqhc")
        self.assertFalse(m.identifier_ok("xray","01C0009808"))
        self.assertFalse(m.identifier_ok("xray","010001"))

    def test_source_boundary(self):
        with self.assertRaises(ValueError):
            m.key_for("other")
        with self.assertRaises(ValueError):
            m.storage.prefix_for("unqualified","a"*64)


if __name__=="__main__":
    unittest.main()
