import unittest
from scripts.qualify_ny_hfis import SOURCES, metadata, profile, compare

class TestHfis(unittest.TestCase):
    def test_distinct_grains_and_native_id_overlap(self):
        g, gi = profile([{"fac_id": "1", "state": "NY"}, {"fac_id": "1", "state": "NY"}, {"fac_id": "2"}], SOURCES["general"][1], "general")
        c, ci = profile([{"fac_id": "1", "attribute_type": "Bed", "measure_value": "0"}, {"fac_id": "1", "measure_value": "2"}, {"fac_id": "3", "measure_value": "-1"}, {}], SOURCES["certification"][1], "certification")
        self.assertEqual(g["repeated_id_row_excess"], 1)
        self.assertEqual(c["measure_states"], {"zero": 1, "positive": 1, "negative": 1, "missing": 1})
        self.assertEqual(c["missing_facility_id_rows"], 1)
        j = compare(gi, ci)
        self.assertEqual(j["shared_native_facility_ids"], 1)
        self.assertEqual(j["general_rows_at_shared_ids"], 2)
        self.assertEqual(j["certification_rows_at_shared_ids"], 2)
        self.assertEqual(j["confirmed_canonical_properties"], 0)
    def test_reject_unapproved_fields_and_bad_id(self):
        for row in ({"fac_id": "1", "facility_name": "TEST"}, {"fac_id": "1.5"}):
            with self.assertRaises(ValueError):
                profile([row], SOURCES["general"][1], "general")
    def test_metadata_schema(self):
        d = {"id": "vn5v-hh5r", "viewType": "tabular", "rowsUpdatedAt": 123,
             "columns": [{"fieldName": "fac_id", "dataTypeName": "number"}, {"fieldName": "state", "dataTypeName": "text"}]}
        self.assertEqual(metadata(d, *SOURCES["general"])["rows_updated_at"], 123)
        d["columns"][0]["dataTypeName"] = "text"
        with self.assertRaises(ValueError):
            metadata(d, *SOURCES["general"])
