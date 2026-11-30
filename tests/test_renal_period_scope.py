"""Reconcile the renal A-7 candidate scope without accessing private data."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class RenalPeriodScopeTest(unittest.TestCase):
    def test_receipt_scope_and_partition_accounting(self):
        evidence = json.loads((ROOT / "research/renal_period_scope_20261130.json").read_text())
        ledger = json.loads((ROOT / "research/azure_archive_inventory_20261126.json").read_text())
        receipts = {r["key"]: r for r in ledger["receipts"]}
        parent = receipts[evidence["parent_index"]["key"]]
        self.assertEqual(parent["source_sha256"], evidence["source_sha256"])
        self.assertEqual(parent["observations"], sum(a["reports"] for a in evidence["annual"]))
        self.assertEqual(next(f["sha256"] for f in parent["files"] if f["path"] == "projection.sqlite3"), evidence["parent_database_sha256"])
        years = {a["year"]: a for a in evidence["annual"]}
        self.assertEqual(len(years), len(evidence["annual"]))
        seen = set()
        for g in evidence["groups"]:
            self.assertFalse(seen.intersection(g["years"]))
            seen.update(g["years"])
            r = receipts[g["key"]]
            self.assertEqual(r["source_sha256"], evidence["source_sha256"])
            self.assertEqual(r["parent_database_sha256"], evidence["parent_database_sha256"])
            self.assertEqual(g["rows"], r["observations"])
            self.assertEqual(g["rows"], sum(years[y]["numeric"] for y in g["years"]))
            self.assertEqual(g["bytes"], sum(f["bytes"] for f in r["files"]))
            self.assertEqual(g["files"], len(r["files"]))
        self.assertEqual(seen, set(years))
        for label, groups in (("full", evidence["groups"]), ("candidate", [g for g in evidence["groups"] if any(int(y) >= 2023 for y in g["years"])])):
            total = evidence[label]
            ys = {y for g in groups for y in g["years"]}
            self.assertEqual(total["report_keys"], sum(years[y]["reports"] for y in ys))
            self.assertEqual(total["numeric_observations"], sum(g["rows"] for g in groups))
            self.assertEqual(total["payload_bytes_including_index_and_audits"], sum(g["bytes"] for g in groups) + sum(f["bytes"] for f in parent["files"]))
            self.assertEqual(total["payload_files"], sum(g["files"] for g in groups) + len(parent["files"]))
        self.assertEqual(evidence["potential_bytes_avoided"], evidence["full"]["payload_bytes_including_index_and_audits"] - evidence["candidate"]["payload_bytes_including_index_and_audits"])
        self.assertEqual(evidence["candidate_group_keys"], [g["key"] for g in evidence["groups"] if any(int(y) >= 2023 for y in g["years"])])
        self.assertEqual(evidence["period_qualified_reports"], 0)
        self.assertEqual(evidence["monetary_values_qualified"], 0)
        self.assertTrue(evidence["period_rule"]["require_actual_report_begin_end_and_source_year_reconciliation"])
        self.assertFalse(evidence["public_row_promotion"])
