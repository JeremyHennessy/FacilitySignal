import unittest
from scripts import build_current_archive_utilization as m

class CurrentUtilizationTests(unittest.TestCase):
    def test_full_audited_population_and_catalog_field_dispositions(self):
        result=m.build(m.audit.load(m.audit.LEDGER),m.audit.load(m.audit.CATALOG),m.audit.load(m.OLD),m.audit.load(m.AUDIT))
        self.assertEqual(result["source_edition_count"],190)
        self.assertEqual(len({(r["source_key"],r["source_sha256"]) for r in result["sources"]}),190)
        self.assertEqual(result["current_cms_catalog"]["datasets"],77)
        self.assertEqual(result["current_cms_catalog"]["original_field_count"],1272)
        self.assertEqual(result["current_cms_catalog"]["guard_withheld_metadata_cells"],90)
        self.assertEqual(result["current_cms_catalog"]["archive_field_dispositions"],{"exact_source_literal":1252,"restricted_presence_only":20})
        cms={r["dataset_id"]:r for r in result["sources"] if r["family"]=="current-cms-hospital-catalog"}
        self.assertEqual([f["field"] for f in cms["4jcv-atw7"]["field_inventory"] if f["delivery_disposition"]=="WITHHELD"],["NPI"])
        self.assertEqual([f["field"] for f in cms["bzsr-4my4"]["field_inventory"] if f["delivery_disposition"]=="WITHHELD"],["Data Last Updated Details"])
        self.assertEqual(sum(f["delivery_disposition"]=="QUALIFIED_CELLS_ONLY" for f in cms["bzsr-4my4"]["field_inventory"]),2)
        for d in cms.values():
            self.assertTrue(d["delivery_verified"])
            self.assertTrue(d["native_route"].startswith("#hospital-"))
            self.assertEqual(d["route_status"]=="LIVE_ACCEPTED",d["native_status"]=="SCOPED_NATIVE_LIVE_LEGACY_MIRROR")
        self.assertEqual(result["unclassified_object_count"],2)
    def test_mutated_identity_is_not_accepted(self):
        ledger=m.audit.load(m.audit.LEDGER);catalog=m.audit.load(m.audit.CATALOG);old=m.audit.load(m.OLD);pin=m.audit.load(m.AUDIT)
        pin["source_edition_identity_sha256"]="0"*64
        with self.assertRaises(ValueError):m.build(ledger,catalog,old,pin)
