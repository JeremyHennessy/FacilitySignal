import json
import sqlite3
import unittest
from pathlib import Path
from scripts.audit_hha_local_value_parity import MEASURES, PINS, audit, compare, run


class HhaLocalValueParityTests(unittest.TestCase):
    def test_missing_zero_duplicate_and_decimal(self):
        self.assertEqual(compare(None, []), "selected_blank_archive_absent")
        self.assertEqual(compare("0", []), "selected_zero_archive_absent")
        self.assertEqual(compare(None, ["0"]), "selected_blank_archive_zero")
        self.assertEqual(compare("0", ["0.0"]), "equal_zero")
        self.assertEqual(compare("1.00", ["1"]), "equal_positive")
        self.assertEqual(compare("1", ["2"]), "different_decimal")
        self.assertEqual(compare("1", ["1", "1"]), "duplicate_coordinate_review")
        self.assertEqual(compare("1.5", ["1.5"]), "invalid_value_review")

    def test_joint_counts_and_correct_worksheet(self):
        a, b = sqlite3.connect(":memory:"), sqlite3.connect(":memory:")
        self.addCleanup(a.close)
        self.addCleanup(b.close)
        a.execute("CREATE TABLE cost_report(report_key, link_state, measures_json)")
        b.executescript("CREATE TABLE reports(report_key); CREATE TABLE numeric_cells(report_key,worksheet,line,col,value_text);")
        b.executemany("INSERT INTO reports VALUES(?)", [("1",), ("2",)])
        for key, link in [("1","same_state"), ("2","unmatched_ccn"), ("3","same_state")]:
            a.execute("INSERT INTO cost_report VALUES(?,?,?)", (key,link,json.dumps(dict.fromkeys(MEASURES,"12"))))
        b.executemany("INSERT INTO numeric_cells VALUES(?,?,?,?,?)", [
            ("1","S300000","00100","00100","12.0"),
            ("1","S300001","01100","00100","12"),
            ("1","S300000","00200","00100","12"),
            ("1","S300000","200","100","12"),
            ("2","S300000","00100","00100","13"),
        ])
        result = audit(a,b)
        self.assertEqual(result["joint_report_key_state_candidates"],1)
        rn,total,lpn,pt = MEASURES
        self.assertEqual(result["measure_comparisons"][rn], {"equal_positive":1,"different_decimal":1,"unmatched_report_key":1})
        self.assertEqual(result["same_state_exact_key_comparisons"][total], {"selected_positive_archive_absent":1})
        self.assertEqual(result["same_state_exact_key_comparisons"][lpn], {"duplicate_coordinate_review":1})
        self.assertFalse(result["public_promotion"])
        self.assertFalse(result["revision_period_parity"])

    def test_pins_and_fail_closed(self):
        ledger = json.loads((Path(__file__).resolve().parents[1]/"research/azure_archive_inventory_20261126.json").read_text())
        for role,key in [("selected","hha-selected-cost-2024"),("detail","hcris-hha-2024")]:
            receipt = next(r for r in ledger["receipts"] if r["key"]==key)
            f = next(f for f in receipt["files"] if f["path"]=="projection.sqlite3")
            self.assertEqual(PINS[role], (f["bytes"],f["sha256"]))
        with self.assertRaisesRegex(ValueError,"pin mismatch"):
            run(Path(__file__),Path(__file__))
