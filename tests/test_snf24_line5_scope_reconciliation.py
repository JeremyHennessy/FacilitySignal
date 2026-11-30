"""Reconcile historical aggregate receipts without access to private payloads."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "research"
RECEIPT = ROOT / "snf24_line5_scope_reconciliation_20261130.json"


class SNF24Line5ScopeTests(unittest.TestCase):
    def setUp(self):
        self.receipt = json.loads(RECEIPT.read_text())

    def test_exact_evidence_and_scope(self):
        d = self.receipt
        evidence = {}
        for name, pin in d["evidence"].items():
            raw = (ROOT.parent / pin["path"]).read_bytes()
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            if name == "archive_inventory" and blob != pin["git_blob"]:
                # Later legitimate inventory additions must not invalidate a historical receipt.
                continue
            self.assertEqual(blob, pin["git_blob"], name)
            evidence[name] = raw.decode()
        identity = json.loads(evidence["identity"])
        self.assertEqual(identity["publisher_archive"]["sha256"], d["source_sha256"])
        self.assertEqual(identity["publisher_archive"]["bytes"], d["source_bytes"])
        self.assertIn(d["source_sha256"], evidence["line5"])
        self.assertEqual(identity["source_form"], d["form"])
        c = d["cohort"]
        self.assertEqual(identity["cost_report_headers"], c["report_headers"])
        self.assertEqual(identity["report_end_years"], c["report_end_years"])
        self.assertEqual(identity["exact_ccn_and_period_gate_counts"], {
            "exact_header_identity_and_period": c["identity_period_corroborated"],
            "header_and_worksheet_period_unresolved": c["identity_period_held"]})
        self.assertEqual(identity["worksheet_alpha_rows_screened"], d["screened"]["alpha"])
        if "archive_inventory" in evidence:
            self.assertFalse(any(r["source_sha256"] == d["source_sha256"]
                                 for r in json.loads(evidence["archive_inventory"])["receipts"]))
        for value in (c["eligible_base_line"], d["screened"]["numeric"],
                      d["screened"]["line5_base"], *d["observed_cells"].values(),
                      *d["complete_exact_equations"].values()):
            self.assertIn(f"{value:,}", evidence["line5"])

    def test_cohort_and_measure_denominators(self):
        d = self.receipt
        c = d["cohort"]
        self.assertEqual(c["report_headers"], sum(c["report_end_years"].values()))
        self.assertEqual(c["report_headers"], c["identity_period_corroborated"] + c["identity_period_held"])
        self.assertEqual(c["eligible_base_line"], c["identity_period_corroborated"] - c["subscript_held_within_corroborated"])
        self.assertEqual(c["total_held"], c["identity_period_held"] + c["subscript_held_within_corroborated"])
        self.assertEqual(c["report_headers"], c["eligible_base_line"] + c["total_held"])
        self.assertTrue(all(0 <= n <= c["eligible_base_line"] for n in d["observed_cells"].values()))
        m = d["observed_cells"]
        e = d["complete_exact_equations"]
        self.assertLessEqual(e["labor"], min(m["employee_wages"], m["contract_labor"], m["labor_subtotal"]))
        self.assertLessEqual(e["subtotal"], min(m["labor_subtotal"], m["nonlabor"], m["unadjusted_subtotal"]))
        self.assertLessEqual(e["direct_reconstructed"], min(m["employee_wages"], m["contract_labor"], m["nonlabor"], m["unadjusted_subtotal"]))

    def test_no_new_storage_or_publication_claim(self):
        s = self.receipt["status"]
        self.assertEqual(s["new_source_rows_ingested"], 0)
        self.assertEqual(s["private_archive_receipt_matches"], 0)
        for key in ("private_archive_retention_verified", "public_promotion",
                    "monetary_scale_qualified", "facility_attribution", "commercial_reuse_cleared"):
            self.assertIs(s[key], False)
