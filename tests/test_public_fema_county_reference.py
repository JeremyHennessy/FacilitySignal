import hashlib,json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class CountyReferenceTest(unittest.TestCase):
    def test_exact_public_edition_and_rating_scope(self):
        raw=(ROOT/"web/fema-county-reference.json").read_bytes()
        pack=json.loads(raw)
        proof=json.loads((ROOT/"research/fema_public_county_reference_20261130.json").read_text())
        prior=json.loads((ROOT/"research/fema_nri_county_archive_20261130.json").read_text())["receipt"]
        self.assertEqual(hashlib.sha256(raw).hexdigest(),proof["sha256"])
        self.assertTrue(proof["public_publisher_only"])
        self.assertEqual(pack["source"]["attributes_sha256"],prior["publisher"]["identity"]["attributes_sha256"])
        self.assertEqual(len(pack["counties"]),3232)
        self.assertEqual(len(pack["hazards"]),19)
        self.assertEqual(len({r[0] for r in pack["counties"]}),3232)
        self.assertEqual(set(pack),{"version","scope","edition","source","hazards","rating_alphabet","rating_literals","counties"})
        self.assertIsNone(pack["rating_literals"][0])
        self.assertIn("Insufficient Data",pack["rating_literals"])
        self.assertIn("No Rating",pack["rating_literals"])
        self.assertIn("Not Applicable",pack["rating_literals"])
        self.assertTrue(all(len(r)==5 and len(r[4])==19 and set(r[4])<=set(pack["rating_alphabet"]) for r in pack["counties"]))
        self.assertEqual(sum(r[1]=="NY" for r in pack["counties"]),62)
        for i,(hazard,_) in enumerate(pack["hazards"]):
            observed=sum(pack["rating_literals"][pack["rating_alphabet"].index(r[4][i])] in {"Very High","Relatively High","Relatively Moderate","Relatively Low","Very Low"} for r in pack["counties"])
            self.assertEqual(observed,prior["summary"]["field_domain_screen"][hazard]["rating_states"].get("standard_rating",0))
