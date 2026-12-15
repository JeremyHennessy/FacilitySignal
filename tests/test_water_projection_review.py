import hashlib
import json
import unittest
from scripts.water_projection_review import count_reports, compare_month, FIELDS


class Review(unittest.TestCase):
    def test_input_order_missing_and_private_fields(self):
        records = [dict(source_row="row-1", sampledatetime="2026-01-12", sampleid="omitted",
                        final="< 1", system="private"), dict(source_row="row-2", borough="Queens")]
        rows = [[r.get(k) for k in FIELDS] for r in records]
        doc = dict(columns=["row", *FIELDS[1:]], rows=rows, version=1, dataset="bkwf-xfky",
                   source="FS-184", month="2026-01")

        def compare():
            body = json.dumps(doc).encode()
            return compare_month("2026-01", body, [(json.dumps(records),)],
                                 dict(bytes=len(body), rows=2, held=False, sha256=hashlib.sha256(body).hexdigest()))

        self.assertEqual(compare(), 2)
        rows.reverse()
        self.assertRaises(ValueError, compare)
        rows.reverse()
        rows[0][2] = ""
        self.assertRaises(ValueError, compare)
        rows[0][2] = None
        doc["columns"].append("system")
        self.assertRaises(ValueError, compare)

    def test_multiple_agents_and_overlapping_care(self):
        records = [(str(i), "2012", "Water", agents, status, venue, None, None, None)
                   for i, (agents, status, venue) in enumerate([
                       ("Other; Legionella sp.", "Suspected; Confirmed", "Hospital; Assisted Living/Rehab"),
                       ("Legionella; Legionella", "Confirmed; Suspected", "Hospital; Hospital"),
                       ("Legionella; Other", "Confirmed", None),
                       ("Legionellaceae", "Confirmed", "Hospital"),
                       ("Legionella", "Suspected", None)], 1)]
        counts = count_reports(records)
        self.assertEqual(counts["clinical_by_onset"], {"2012": 2})
        self.assertEqual(counts["clinical_settings"], {"Hospital": 2, "Assisted Living/Rehab": 1})
        self.assertEqual(counts["etiology_status"], {"confirmed": 1, "unresolved": 2, "suspected": 1})
        self.assertEqual(counts["area"], {"Unreported": 5})
        self.assertEqual(counts["legionella_by_area"], {"Unreported": 4})
