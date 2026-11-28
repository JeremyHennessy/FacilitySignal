"""Reconcile explicit public aggregate projection and reject unexpected types."""
import copy,json,unittest
from pathlib import Path
from scripts.build_public_intelligence import VHA_OP22_RECEIPT,build,vha_op22_group
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads((ROOT/p).read_text())
class PublicIntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.ledger=read("research/coverage_status.json")
        self.cap=read("research/public_capability_audit_20261126.json")
        self.spec=read("scripts/public_intelligence_spec.json")
    def test_exact_projection(self):
        self.assertEqual(build(self.ledger,self.cap,self.spec),read("web/public-intelligence.json"))
    def test_vha_op22_is_a_pinned_aggregate_not_a_provider_export(self):
        raw=VHA_OP22_RECEIPT.read_bytes()
        group=vha_op22_group(raw)
        self.assertEqual(group["columns"],["Coverage in the reviewed release","Records"])
        self.assertEqual([r[1] for r in group["rows"]],[132,132,128,4,4,1])
        self.assertIn("Not available is not zero",group["note"])
        self.assertIn("A missing footnote 24 does not establish a standalone site result",group["note"])
        self.assertNotIn("10015F",json.dumps(group))
        self.assertEqual(read("web/vha-op22-coverage.json")["group"],group)
        archived=build(self.ledger,self.cap,self.spec)["sections"]
        self.assertFalse(any(g["id"]=="vha-op22-coverage" for s in archived for g in s["groups"]))
        from scripts.build_pages_bundle_from_blob import RUNTIME
        self.assertNotIn("web/vha-op22-coverage.json",RUNTIME)
        with self.assertRaisesRegex(ValueError,"receipt changed"): vha_op22_group(raw+b" ")
    def test_future_fields_not_exposed(self):
        expected=build(self.ledger,self.cap,self.spec)
        self.ledger["private_future"]={"name":"DO_NOT_PUBLISH"}
        self.ledger["sources"][0]["individual_record"]="DO_NOT_PUBLISH"
        self.assertEqual(expected,build(self.ledger,self.cap,self.spec))
    def test_reconcile_capability_observations(self):
        self.assertEqual(sum(sum(x for x in v.values() if x is not None) for v in self.cap["iqies_field_states"].values()),self.cap["derived_observations"]["iqies"])
        self.assertEqual(sum(sum(x for x in v.values() if x is not None) for v in self.cap["qies_field_distributions"].values()),self.cap["derived_observations"]["qies"])
        self.assertEqual(sum(self.cap["derived_observations"].values()),self.ledger["national_date_normalization_qualified_baseline"]["capability_observations"])
    def test_reconcile_compliance_and_identity(self):
        ce=self.ledger["citation_evidence_qualified_baseline"]
        cd=self.ledger["citation_dictionary_qualified_baseline"]["audit"]
        sc=self.ledger["service_context_qualified_baseline"]["audit"]
        self.assertEqual(sum(ce["source_domains"].values()),ce["citation_rows"])
        for k in ("nursing-fire","nursing-health"):
            self.assertEqual(sum(cd["sources"][k]["lookup_match_counts"].values()),cd["sources"][k]["rows"])
            self.assertEqual(sum(sc["sources"][k]["research_context_counts"].values()),sc["sources"][k]["rows"])
        d=self.ledger["national_date_normalization_qualified_baseline"]
        self.assertEqual(sum(d["date_state_counts"].values()),d["status_observations"])
    def test_reject_unexpected_type(self):
        self.ledger["national_date_normalization_qualified_baseline"]["source_records"]={"private":"value"}
        with self.assertRaises(ValueError):build(self.ledger,self.cap,self.spec)
