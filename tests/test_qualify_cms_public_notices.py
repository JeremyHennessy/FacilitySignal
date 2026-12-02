import unittest
from scripts import qualify_cms_public_notices as m

class PublicNoticeTests(unittest.TestCase):
    def fixture(self):
        header="".join("<th>"+x+"</th>" for x in m.HEADER)
        rows=[("2025-01-02","Private Fixture Lab","Limitation of CLIA cert","01D1234567","Clinical Lab","AL"),
              ("2025-02-02","Private Fixture Lab","Limitation of CLIA cert Lifted","01D1234567","Clinical Lab","AL"),
              ("2025-02-03","Example Provider","Termination Notice","001234","Hospital","AL")]
        return ("<table><tr>"+header+"</tr>"+"".join("<tr>"+"".join("<td>"+x+"</td>" for x in row)+"</tr>" for row in rows)+"</table>").encode()
    def test_notice_grain_and_privacy(self):
        r=m.qualify(self.fixture())
        self.assertEqual(r["notice_rows"],3)
        self.assertEqual(r["distinct_nonblank_reported_identifiers"],2)
        self.assertEqual(r["provider_type_state_identifier_keys_with_multiple_actions"],1)
        self.assertEqual(r["identifier_shape_counts"],{"clia_10":2,"numeric_6":1})
        self.assertNotIn("Private Fixture Lab",str(r));self.assertNotIn("01D1234567",str(r))
        self.assertEqual(r["retained_source_rows"],0);self.assertFalse(r["public_promotion"])
    def test_unknown_category_not_emitted(self):
        r=m.qualify(self.fixture().replace(b"Termination Notice",b"private fixture unexpected category"))
        self.assertEqual(r["unknown_action_rows"],1);self.assertNotIn("private fixture",str(r))
    def test_layout_diagnostic_counts_only(self):
        raw=self.fixture().replace(b"Private Fixture Lab",b"Provider Name Private Fixture Lab",1)
        d=m.layout_diagnostic(raw)
        self.assertEqual(d["columns"]["Provider Name"],{"exact_prefix":1,"label_only":0,"empty":0})
        self.assertNotIn("Private Fixture Lab",str(d))
    def test_uniform_responsive_labels(self):
        raw=self.fixture()
        rows=m.native(raw)
        prefixed=[tuple(h+" "+v for h,v in zip(m.HEADER,row)) for row in rows]
        normalized,counts=m.strip_uniform_layout_labels(prefixed)
        self.assertEqual(normalized,rows)
        self.assertTrue(all(n==3 for n in counts.values()))
        mixed=list(prefixed);mixed[0]=rows[0]
        with self.assertRaises(ValueError):m.strip_uniform_layout_labels(mixed)
        header="".join("<th>"+h+"</th>" for h in m.HEADER)
        payload=("<table><tr>"+header+"</tr>"+"".join("<tr>"+"".join("<td>"+v+"</td>" for v in row)+"</tr>" for row in prefixed)+"</table>").encode()
        self.assertEqual(m.qualify(payload)["notice_rows"],3)
        self.assertEqual(m.qualify(payload)["uniform_layout_label_counts"],counts)
    def test_single_state_label_only_preserves_missing_state(self):
        rows=m.native(self.fixture())
        prefixed=[tuple(h+" "+v for h,v in zip(m.HEADER,row)) for row in rows]
        prefixed[0]=(*prefixed[0][:-1],"State")
        clean,counts=m.strip_uniform_layout_labels(prefixed)
        self.assertEqual(clean[0][5],"")
        self.assertEqual(counts["State"],2)
        self.assertEqual(clean[0][:5],rows[0][:5])
        header="".join("<th>"+h+"</th>" for h in m.HEADER)
        payload=("<table><tr>"+header+"</tr>"+"".join("<tr>"+"".join("<td>"+v+"</td>" for v in row)+"</tr>" for row in prefixed)+"</table>").encode()
        self.assertEqual(m.qualify(payload)["jurisdiction_counts"],{"AL":2,"missing":1})
        self.assertEqual(m.qualify(payload)["missing_reported_state_rows"],1)
        for bad in [(*prefixed[1][:-1],"AL"),(*prefixed[1][:-1],"State")]:
            mixed=list(prefixed);mixed[1]=bad
            with self.assertRaises(ValueError):m.strip_uniform_layout_labels(mixed)
        mixed=list(prefixed);mixed[1]=(*mixed[1][:2],"Action Type",*mixed[1][3:])
        with self.assertRaises(ValueError):m.strip_uniform_layout_labels(mixed)
    def test_date_diagnostic_preserves_uncertainty(self):
        raw=self.fixture().replace(b"2025-01-02",b"01/02/2025")
        self.assertEqual(m.date_diagnostic(raw)["date_shapes"],{"iso_day":2,"slash_date":1})
        self.assertEqual(m.date_shape("2025-02-30"),"invalid_iso")
        self.assertEqual(m.date_shape("2025-2-3"),"unpadded_iso")
        self.assertEqual(m.date_shape(""),"missing")
        self.assertEqual(m.date_shape("2025-01-01 10:00:00"),"iso_timestamp")
        with self.assertRaises(ValueError):m.qualify(raw)
    def test_date_signature_masks_source_values(self):
        self.assertEqual(m.date_signature("Fixture 2025-01-02"),"AAAAAAA 9999-99-99")
        raw=self.fixture().replace(b"2025-01-02",b"Date of Notice: 2025-01-02")
        r=m.date_diagnostic(raw)
        self.assertEqual(r["known_layout_flags"],{"exact_header_prefix":1,"header_plus_iso":1})
        self.assertEqual(r["iso_token_counts"],{1:3})
        self.assertNotIn("2025-01-02",str(r))
    def test_shape_diagnostic_does_not_emit_unknown_headers_or_values(self):
        raw=self.fixture().replace(b"Provider Name",b"Fixture Secret Header")
        shape=m.table_shape(raw)
        self.assertEqual(shape["candidate_table_count"],1)
        self.assertIn("unrecognized",shape["candidate_tables"][0]["header_positions"])
        self.assertNotIn("Fixture Secret Header",str(shape))
        self.assertNotIn("Private Fixture Lab",str(shape))
    def test_fail_closed_bad_header_and_date(self):
        for raw in (self.fixture().replace(b"Provider CCN #",b"Other"),self.fixture().replace(b"2025-01-02",b"2025-02-30"),self.fixture()+self.fixture()):
            with self.assertRaises(ValueError):m.qualify(raw)

if __name__=="__main__":unittest.main()
