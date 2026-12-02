import hashlib
import json
import unittest
from unittest.mock import patch
from scripts import probe_oig_cia_institutional as p

class InstitutionalTests(unittest.TestCase):
    def test_exact_name_city_state(self):
        index={("example hospital","example city","WA"):{("hospital","123456")}}
        self.assertEqual(p.classify("Example Hospital","Example City, WA •",index),"single_exact_directory_candidate")
        self.assertEqual(p.classify("Example Hospital","Other City, WA",index),"no_exact_directory_candidate")
        self.assertEqual(p.classify("Example Hospital and Dr. Private","Example City, WA",index),"mixed_or_unqualified_title")
        self.assertEqual(p.classify("Example Hospital","Example City, WA and Other City, OR",index),"non_single_location")
        index[("example hospital","example city","WA")].add(("nursing","234567"))
        self.assertEqual(p.classify("Example Hospital","Example City, WA",index),"multiple_directory_candidates")
    def test_card_reconciliation_and_no_retained_identity(self):
        cards="<h2>Example Hospital</h2><p>Example City, WA • Corporate Integrity Agreement • Effective Nov 05, 2026</p>"
        cards+= "<h2>Dr. PRIVATE TEST</h2><p>Example City, WA • Integrity Agreement • Closed Oct 07, 2026</p>"*19
        raw=("<html><body><p>Showing 1–20 of 334 Agreements Sorted by Latest Update</p>"+cards+"</body></html>").encode()
        result=p.compare(raw,{("example hospital","example city","WA"):{("hospital","123456")}})
        self.assertEqual(result["counts"],{"mixed_or_unqualified_title":19,"single_exact_directory_candidate":1})
        self.assertEqual(result["retained_rows"],0)
        self.assertNotIn("PRIVATE",json.dumps(result))
        self.assertNotIn("123456",json.dumps(result))
        self.assertFalse(result["public_promotion"])
    def test_unstructured_heading_stops(self):
        raw=("<p>Showing 1–20 of 334 Agreements Sorted by Latest Update</p><h2>Private</h2>"+ "<p>Example City, WA • Corporate Integrity Agreement • Effective Nov 05, 2026</p>"*20).encode()
        with self.assertRaises(p.ContractError):
            p.compare(raw,{})
    def test_directory_git_blob_gate(self):
        raw=json.dumps({"source":"hospital","release":"fixture","row_count":1,"records":[{"name":"Example Hospital","city":"Example City","state":"WA","ccn":"123456"}]}).encode()
        blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        with patch.object(p,"DIRECTORIES",{"hospital":("fixture",1,blob)}):
            index,evidence=p.directory_index({"hospital":raw})
            self.assertEqual(len(index),1)
            self.assertEqual(evidence["hospital"]["git_blob"],blob)
            with self.assertRaisesRegex(p.ContractError,"directory_git_blob"):
                p.directory_index({"hospital":raw+b" "})
