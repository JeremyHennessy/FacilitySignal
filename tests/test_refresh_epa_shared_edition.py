import copy,unittest
from scripts import refresh_epa_shared_edition as m

class SharedEditionTests(unittest.TestCase):
    def test_identity_is_compatible_with_old_editions(self):
        import json,hashlib
        root=m.inv.ROOT/"research"
        proofs=[json.loads((root/"epa_frs_institutional_archive_20261130.json").read_text())]
        proofs+=json.loads((root/"grants_epa_mn_six_recovery_receipts_20261130.json").read_text())["proofs"]
        for kind,(_,_,key,digest) in m.PINS.items():
            rec=next(p["receipt"] for p in proofs if p["receipt"]["key"]==key)
            v=m.identity(kind,rec["publisher"]["raw_source"]["sha256"],rec["publisher"]["identity"]["directory_pins"])
            self.assertEqual(v,rec["publisher"]["identity"])
            self.assertEqual(hashlib.sha256(json.dumps(v,sort_keys=True,separators=(",",":")).encode()).hexdigest(),digest)
    def test_exact_member_count_crc_and_scope(self):
        a={"selected_members":{"A":{"rows":{"screened":5},"uncompressed_bytes":10,"zip_crc32":"01020304"}},
           "source_rows_screened":5,"site_or_system_rows_retained":0}
        for field in ("input","screened"):
            c={"source_rows":{"A":{field:5}},"members":{"A":{"bytes":10,"crc32":"01020304"}},
               "confirmed_property_links":0,"confirmed_current_compliance":0}
            m.parity(a,c)
            bad=copy.deepcopy(c);bad["members"]["A"]["crc32"]="wrong"
            with self.assertRaises(ValueError):m.parity(a,bad)
            bad=copy.deepcopy(c);bad["source_rows"]["A"][field]=4
            with self.assertRaises(ValueError):m.parity(a,bad)
    def test_stability(self):
        h={"etag":"a","last_modified":"date","bytes":10}
        m.stable(h,h,h)
        with self.assertRaises(ValueError):m.stable(h,h,{**h,"etag":"b"})
