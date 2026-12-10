import json
import unittest
from decimal import Decimal
from scripts.qualify_snf_contract_labor_projection import project

class ProjectionTest(unittest.TestCase):
    def setUp(self):
        self.pack = {"form": "snf", "records": [
            {"report_key": k, "ccn": "012345", "state": "NY", "period_begin": "2024-01-01", "period_end": "2024-12-31", "measures": {"private_extra": 999}}
            for k in ("0002", "0001")]}
        self.identity = {k: ("012345", "NY", "1/1/2024", "12/31/2024") for k in ("0001", "0002")}
        self.numeric = {"0001": {"Contract Labor": (Decimal("50"), "positive")}, "0002": {"Contract Labor": (None, "blank")}}
        self.expected = {"capacity_reports": 2, "counts": {"equal_positive_integer": 1, "puf_missing_archive_absent": 1}}

    def test_exact_allowlist_missingness_and_order(self):
        raw = project(self.pack, self.identity, self.numeric, self.expected)
        self.pack["records"].reverse()
        self.assertEqual(raw, project(self.pack, self.identity, self.numeric, self.expected))
        rows = json.loads(raw)["records"]
        self.assertEqual([r["report_key"] for r in rows], ["0001", "0002"])
        self.assertEqual([r["contract_labor_usd"] for r in rows], [50, None])
        self.assertEqual(set(rows[0]), {"report_key", "ccn", "state", "period_begin", "period_end", "contract_labor_usd"})
        self.assertEqual(rows[0]["ccn"], "012345")

    def test_conflicts_and_unqualified_domains_fail_closed(self):
        for v, state in [(Decimal("0"), "zero"), (Decimal("-1"), "negative"), (Decimal("1.5"), "positive"), (Decimal("9007199254740992"), "positive"), (None, "suppressed")]:
            self.numeric["0001"]["Contract Labor"] = (v, state)
            with self.assertRaises(ValueError):
                project(self.pack, self.identity, self.numeric, self.expected)
        self.numeric["0001"]["Contract Labor"] = (Decimal("50"), "positive")
        self.identity["0001"] = ("012346", "NY", "1/1/2024", "12/31/2024")
        with self.assertRaises(ValueError):
            project(self.pack, self.identity, self.numeric, self.expected)
        self.identity["0001"] = ("012345", "NY", "1/1/2024", "12/31/2024")
        self.pack["records"].append(self.pack["records"][0])
        with self.assertRaises(ValueError):
            project(self.pack, self.identity, self.numeric, self.expected)

    def test_receipt_drift_rejected(self):
        self.expected["counts"]["equal_positive_integer"] = 2
        with self.assertRaises(ValueError):
            project(self.pack, self.identity, self.numeric, self.expected)
