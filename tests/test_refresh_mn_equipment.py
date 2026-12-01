import csv, tempfile, unittest
from pathlib import Path
from scripts import refresh_mn_equipment as m

class RefreshTests(unittest.TestCase):
    def test_metadata_gate(self):
        a={"etag":"old","last_modified":"old","bytes":1}
        b={"etag":"new","last_modified":"new","bytes":2}
        self.assertFalse(m.choose([b,b],b)[0])
        self.assertTrue(m.choose([a,b],b)[0])
        self.assertFalse(m.choose([{},{}],b)[0])
    def test_source_identity_and_change(self):
        a={"etag":"old","last_modified":"old","bytes":1}
        g={**a,"url":"expected","final_url":"expected"}
        m.stable(a,g,a,"expected")
        with self.assertRaises(ValueError):m.stable(a,g,{**a,"etag":"new"},"expected")
        with self.assertRaises(ValueError):m.stable(a,{**g,"final_url":"other"},a,"expected")
    def test_same_edition_aggregate_and_candidate(self):
        kind="mn-elevator";scope=m.source.SCOPES[kind]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);raw=root/"source.csv"
            row=dict.fromkeys(scope["headers"],"")
            row.update(Asset_Number="EL001",BusinessName="Example Hospital",SiteAddr="12 Main St",
                       Location_City="Example",Location_Zip="55101",Status="Registered",ExpirationDate="01/15/2026")
            with raw.open("w",encoding="cp1252",newline="") as f:
                w=csv.DictWriter(f,fieldnames=scope["headers"]);w.writeheader();w.writerow(row)
                w.writerow({**row,"Asset_Number":"EL002","BusinessName":"Other business"})
            identity=m.frs.identity("Example Hospital","12 Main St","Example","MN","55101")
            (ap,a),(cp,c)=m.build(kind,raw,root,{identity:[("hospital","MN","240001")]})
            self.assertEqual(a["source_rows_screened"],2)
            self.assertEqual(c["input_rows"],2)
            self.assertEqual(c["stored_rows"],1)
            self.assertEqual(c["candidate_pair_rows"],1)
            self.assertEqual(a["field_nonblank_counts"],c["source_nonblank_field_counts"])
            self.assertEqual(m.institutional.recover(kind,cp,c),1)
            self.assertNotIn(b"Example Hospital",ap.read_bytes())
            self.assertNotIn(b"Example Hospital",cp.read_bytes())
