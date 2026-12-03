import unittest,tempfile
from datetime import datetime
from pathlib import Path
from scripts import enrich_qcor_hospice as e
from scripts import archive_qcor_hospice as p

def raw(ident="A01501",state="California",ev="1234567 ",cfr="42 CFR 418.54(d)"):
    return [ident,"HELD NAME","HELD ADDRESS","HELD CITY",state,"12345","HELD REGION",None,
            "CHAP","Initial",datetime(2025,1,1),ev,None,"L1234","HELD DESCRIPTION",cfr,"Standard","No"]+["HELD NARRATIVE"]*11

class EnrichedTests(unittest.TestCase):
    def test_reference(self):
        self.assertEqual(e.codes()["A0"],"CA")
        self.assertEqual(e.codes()["E3"],"TX")
        self.assertEqual(e.STATE_LABELS["california"],"CA")
        self.assertEqual(e.STATE_LABELS["district of columbia"],"DC")
        self.assertEqual(e.STATE_LABELS["northern mariana islands"],"MP")
        self.assertEqual(e.proof()["summary"]["stored_rows"],89041)
    def test_provider(self):
        c=e.codes()
        self.assertEqual(e.provider("A01501","California",c),("A01501","CA","documented_same_state"))
        self.assertEqual(e.provider("E31501","NV",c),("E31501","TX","reported_state_conflict"))
        self.assertEqual(e.provider("A00001","CA",c),(None,None,"outside_hospice_range"))
        self.assertEqual(e.provider("E91501","CA",c),(None,None,"unqualified_prefix"))
        self.assertEqual(e.provider("Pending","CA",c),(None,None,"pending"))
    def test_source_literals(self):
        self.assertEqual(e.event("1234567 "),("1234567 ","opaque_padded_numeric"))
        self.assertEqual(e.event("ABC2025:ABC:1234567:A"),("ABC2025:ABC:1234567:A","opaque_compound"))
        self.assertEqual(e.event("Jane Example"),(None,"unqualified_literal"))
        self.assertEqual(e.cfr("42 CFR 418.54(d)"),("42 CFR 418.54(d)","bounded_reported_reference"))
        self.assertEqual(e.cfr("HELD DESCRIPTION"),(None,"unqualified_literal"))
    def test_exact_original_and_roundtrip(self):
        raws=[raw(),raw("451500","TX","AB12","HELD CFR")];olds=[p.project_row(i,r) for i,r in enumerate(raws,2)]
        pin={"summary":p.summarize(olds,2),"publisher":{"projected_rows_sha256":p.rows_digest(olds)}}
        rows=[e.extend(o,r,e.codes()) for o,r in zip(olds,raws)]
        self.assertEqual([x[:len(p.COLS)] for x in rows],olds)
        self.assertNotIn("HELD",repr(rows))
        summary=e.summarize(rows,pin,e.codes(),2)
        self.assertEqual(summary["ccn_qualification_counts"],{"documented_same_state":2})
        self.assertEqual(summary["prior_held_ccn_dispositions"],{"documented_same_state":1})
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/"projection.sqlite3";e.write(rows,path)
            back,result=e.read(path,pin,e.codes(),2)
            self.assertEqual((back,result),(rows,summary))
            self.assertNotIn(b"HELD",path.read_bytes())
        bad=list(rows);bad[0]=(999,)+bad[0][1:]
        with self.assertRaises(ValueError):e.summarize(bad,pin,e.codes(),2)
