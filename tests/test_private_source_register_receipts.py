"""The source register's current status is explicitly evidence-backed, not a publication grant."""
import json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(name):return json.loads((ROOT/"research"/name).read_text())
class PrivateSourceRegisterReceiptTest(unittest.TestCase):
    def test_receipt_backed_statuses(self):
        plan=read("private_source_register_receipt_map_20261126.json");ledger=read("azure_archive_inventory_20261126.json")
        cov=read("coverage_status.json");overlay={x["id"]:x for x in cov["sources"]}
        original={x["id"] for x in read("facilitysignal_source_register_v0.2.json")["sources"]}
        self.assertEqual(len(plan["sources"]),29)
        for ident,rule in plan["sources"].items():
            with self.subTest(ident=ident):
                self.assertIn(ident,original);row=overlay[ident];self.assertEqual(row["status"],row["historical_qualification_status"])
                self.assertIn("historical_qualification_status",row)
                e=row["private_archive_evidence"];self.assertEqual(e["status"],rule["status"]);self.assertEqual(e["display_status"],rule["display_status"])
                pins=[x for x in ledger["receipts"] if x["key"].startswith(rule["prefix"])] if "prefix" in rule else [x for x in ledger["receipts"] if x["key"] in rule["keys"]]
                self.assertTrue(pins)
                self.assertEqual(e["receipt_keys"],sorted({x["key"] for x in pins}))
                self.assertEqual(e["release_observations"],sum(x["observations"] for x in pins if x["kind"] in ("publisher","supplemental_numeric")))
                self.assertEqual(e["aggregate_source_rows_screened"],sum(x["screened_observations"] for x in pins if x["kind"]=="aggregate"))
                self.assertFalse(e["public_promotion"]);self.assertEqual(e["consolidated_audit_run"],rule.get("consolidated_audit_run",plan["consolidated_audit_run"]))
                if "archive_readback_run" in rule:self.assertEqual(e["archive_readback_run"],rule["archive_readback_run"]);self.assertIn(e["archive_readback_run"],[p["run"] for p in pins])
    def test_latest_metadata_audit_and_ownership_status(self):
        cov=read("coverage_status.json")
        ledger=read("azure_archive_inventory_20261126.json")
        plan=read("private_source_register_receipt_map_20261126.json")
        latest=cov["latest_consolidated_private_checkpoint"]
        self.assertEqual(latest["consolidated_audit_run"],45900897912)
        self.assertEqual(cov["current_pinned_archive_inventory"]["totals"],ledger["totals"])
        self.assertEqual(cov["current_pinned_archive_inventory"]["checksum_verified_payloads_across_evidence"],294)
        self.assertEqual(cov["current_pinned_archive_inventory"]["independent_incremental_receipt_evidence_for_294"]["prior_consolidated_metadata_audit_payload_files"],290)
        self.assertEqual(cov["current_pinned_archive_inventory"]["independent_incremental_receipt_evidence_for_294"]["additional_verified_payload_files"],4)
        current=cov["current_pinned_archive_inventory"]["consolidated_metadata_audit_for_220"]
        self.assertEqual(current["status"],"PASS")
        self.assertEqual(current["run"],46426046823)
        self.assertEqual(current["totals"]["payload_files"],220)
        self.assertEqual(current["totals"]["source_observations"],118001254)
        audit222=cov["current_pinned_archive_inventory"]["consolidated_metadata_audit_for_222"]
        self.assertEqual(audit222["status"],"PASS");self.assertEqual(audit222["run"],46430991397);self.assertEqual(audit222["totals"]["payload_files"],222)
        audit224=cov["current_pinned_archive_inventory"]["consolidated_metadata_audit_for_224"]
        self.assertEqual(audit224["status"],"PASS");self.assertEqual(audit224["run"],46432688503);self.assertEqual(audit224["totals"]["payload_files"],224)
        audit226=cov["current_pinned_archive_inventory"]["consolidated_metadata_audit_for_226"]
        self.assertEqual(audit226["status"],"PASS");self.assertEqual(audit226["run"],46438700071);self.assertEqual(audit226["totals"]["payload_files"],226)
        audit230=cov["current_pinned_archive_inventory"]["consolidated_metadata_audit_for_230"]
        self.assertEqual(audit230["status"],"PASS");self.assertEqual(audit230["run"],46444807072);self.assertEqual(audit230["totals"]["payload_files"],230)
        self.assertEqual(cov["current_pinned_archive_inventory"]["consolidated_metadata_audit_for_236"]["run"],46450166500)
        self.assertEqual(cov["current_pinned_archive_inventory"]["consolidated_metadata_audit_for_248"]["run"],46485959110)
        self.assertEqual(cov["current_pinned_archive_inventory"]["consolidated_metadata_audit_for_250"]["run"],46497301639)
        self.assertEqual(cov["current_pinned_archive_inventory"]["consolidated_metadata_audit_for_252"]["run"],46501973047)
        audit254=cov["current_pinned_archive_inventory"]["consolidated_metadata_audit_for_254"]
        self.assertEqual(audit254["status"],"PASS")
        self.assertEqual(audit254["run"],46506557351)
        self.assertEqual(audit254["job"],142158513130)
        self.assertEqual(audit254["totals"],{"aggregate_evidence_releases":9,"aggregate_source_rows_screened":40787614,"derived_candidate_observations":28722,"derived_enrollment_corroboration_rows":40709,"derived_institutional_observations":101534,"payload_bytes":10971853547,"payload_files":254,"publisher_releases":74,"repository_data_evidence_files":73,"repository_supplemental_data_files":13,"source_observations":118147534,"supplemental_numeric_archives":41,"supplemental_numeric_observations":107619587})
        self.assertEqual(audit254["totals"]["payload_files"],254)
        self.assertEqual(audit254["totals"]["source_observations"],118147534)
        self.assertEqual(audit254["totals"]["payload_bytes"],10971853547)
        self.assertIs(audit254["payload_sha256_recomputed"],False)
        self.assertIs(audit254["national_and_extension_pointers_unchanged"],True)
        self.assertEqual(audit254["writes"],0)
        audit266=cov["current_pinned_archive_inventory"]["consolidated_metadata_audit_for_266"]
        self.assertEqual(audit266["status"],"PASS")
        self.assertEqual(audit266["run"],46556015114)
        self.assertEqual(audit266["job"],142331293300)
        self.assertEqual(audit266["totals"]["payload_files"],266)
        self.assertEqual(audit266["totals"]["source_observations"],118147655)
        self.assertEqual(audit266["totals"]["payload_bytes"],10971944523)
        self.assertIs(audit266["payload_sha256_recomputed"],False)
        self.assertIs(audit266["national_and_extension_pointers_unchanged"],True)
        self.assertEqual(audit266["writes"],0)
        self.assertFalse(current["payload_sha256_recomputed"])
        self.assertEqual(latest["totals"]["source_observations"],117921992)
        self.assertEqual(latest["prior_full_readback"]["payload_files"],212)
        self.assertEqual(latest["totals"]["payload_files"],216)
        self.assertEqual(plan["consolidated_audit_run"],latest["consolidated_audit_run"])
        rows={r["id"]:r for r in cov["sources"]}
        for ident,count in (("FS-049",21734),("FS-050",18763)):
            r=rows[ident]
            self.assertEqual(r["status"],"discovered_not_tested")
            self.assertEqual(r["private_archive_evidence"]["release_observations"],count)
            self.assertEqual(r["private_archive_evidence"]["display_status"],"Private archive (partial)")
            self.assertFalse(r["private_archive_evidence"]["public_promotion"])
        self.assertEqual(rows["FS-039"]["private_archive_evidence"]["consolidated_audit_run"],45900897912)
    def test_dec01_native_semantic_evidence_and_272_audit(self):
        cov=read("coverage_status.json")
        proof=read("echo_nc_native_semantic_evidence_20261201.json")
        current=cov["current_pinned_archive_inventory"]
        audit=current["consolidated_metadata_audit_for_272"]
        self.assertEqual(audit,proof["consolidated_metadata_audit"])
        self.assertEqual(audit["totals"]["payload_files"],272)
        self.assertEqual(audit["totals"]["source_observations"],118161974)
        self.assertEqual(current["consolidated_metadata_audit_for_276"]["totals"]["payload_files"],276)
        self.assertEqual(current["consolidated_metadata_audit_for_276"]["totals"]["source_observations"]-audit["totals"]["source_observations"],372)
        self.assertEqual(audit["run"],46601519025)
        self.assertEqual(audit["status"],"PASS")
        self.assertEqual(audit["writes"],0)
        self.assertFalse(audit["payload_sha256_recomputed"])
        echo=proof["echo"]["result"]
        self.assertEqual(echo["stored_rows"],14073)
        self.assertEqual(echo["projected_grain"]["groups_with_multiple_observations"],560)
        self.assertEqual(echo["unit_states"]["unqualified"],27)
        self.assertEqual(echo["unit_conversions"],0)
        self.assertFalse(echo["public_row_promotion"])
        nc=proof["nc"]["result"]
        self.assertIsNone(nc["cross_workbook_exact_typed_site_tuple_overlap"])
        for source,n in (("hospital",119),("ambulatory_surgical",164)):
            row=nc["sources"][source]
            self.assertEqual(row["distinct_typed_license_literals"],n)
            self.assertFalse(row["site_tuple_roles_qualified"])
            self.assertEqual(row["explicit_fid_header_positions"],[])
            self.assertEqual(row["retained_rows"],0)
            self.assertEqual(row["confirmed_property_links"],0)
    def test_crosswalk_receipt_scope(self):
        q=read("hcris_direct_measure_crosswalk_20261126.json")
        self.assertEqual(set(q["forms"]),{"hospital","snf"})
        self.assertFalse(q["monetary_scale_qualified"]);self.assertFalse(q["public_promotion"])
        for form,n in (("hospital",9),("snf",8)):
            r=q["forms"][form];self.assertEqual(len(r["measures"]),n)
            self.assertTrue(all(x["qualification"]=="matched_report_parity_supported" and not x["comparisons"].get("unequal_decimal") for x in r["measures"].values()))
            self.assertFalse(r["individual_values_retained"]);self.assertFalse(r["facility_financial_attribution"])


    def test_dec01_planning_overlap_and_276_inventory(self):
        proof=read("nc_planning_overlap_and_276_archive_evidence_20261201.json")
        cov=read("coverage_status.json")
        a=proof["consolidated_metadata_audit"]["result"]
        self.assertEqual(a,cov["current_pinned_archive_inventory"]["consolidated_metadata_audit_for_276"])
        self.assertEqual(a["totals"],cov["current_pinned_archive_inventory"]["consolidated_metadata_audit_for_276"]["totals"])
        self.assertEqual((a["run"],a["job"],a["status"]),(46641357016,142621260894,"PASS"))
        self.assertFalse(a["payload_sha256_recomputed"]);self.assertTrue(a["national_and_extension_pointers_unchanged"]);self.assertEqual(a["writes"],0)
        p=proof["nc_planning_overlap"];r=p["result"]
        self.assertEqual((p["run"],p["job"],r["status"]),(46641813805,142622776053,"PASS"))
        self.assertEqual((r["planning_facility_rows"],r["decision_rows"],r["response_rows"],r["excluded_area_recommendations"]),(62,121,246,34))
        self.assertEqual(r["planning_fid_partition"],{"decision_only":8,"response_only":0,"both_prior_registers":0,"neither_prior_register":54})
        self.assertEqual(r["decision_observations_with_shared_fid"],8)
        self.assertEqual(r["response_observations_with_shared_fid"],0)
        self.assertEqual(r["checksum_files"],6)
        self.assertEqual(set(r["parents"]),{"nc-con-2026-decisions","nc-con-2026-no-review-exemptions","nc-smfp-2027-recommended-needs"})
        ledger=read("azure_archive_inventory_20261126.json")
        for key,val in r["parents"].items():
            pins=[x for x in ledger["receipts"] if x["key"]==key and x["source_sha256"]==val["source_sha256"]]
            self.assertEqual(len(pins),1)
            self.assertEqual(pins[0]["observations"],val["observations"])
        for key in ("retained_pair_rows","confirmed_same_projects","confirmed_facility_or_property_links","confirmed_installed_equipment","confirmed_procurement_intent","publisher_downloads","azure_writes"):
            self.assertEqual(r[key],0)
        self.assertFalse(r["public_promotion"]);self.assertTrue(r["national_pointer_unchanged"])

    def test_nei_increment_preserves_completed_audit_scope(self):
        current=read("coverage_status.json")["current_pinned_archive_inventory"]
        proof=read("nei_native_healthcare_archive_20261201.json")
        prior=current["consolidated_metadata_audit_for_276"]["totals"]
        expected=dict(prior)
        expected["payload_files"]+=len(proof["receipt"]["files"])
        expected["payload_bytes"]+=proof["receipt"]["total_bytes"]
        expected["publisher_releases"]+=1
        expected["source_observations"]+=proof["independent_restore"]["restored_rows"]
        self.assertEqual(current["consolidated_metadata_audit_for_278"]["totals"],expected)
        self.assertFalse(proof["receipt"]["public_promotion"])

    def test_nei_278_consolidated_metadata_audit(self):
        current=read("coverage_status.json")["current_pinned_archive_inventory"]
        a=current["consolidated_metadata_audit_for_278"]
        self.assertEqual((a["run"],a["job"],a["status"]),(46692125465,142802381920,"PASS"))
        self.assertEqual(a["totals"]["payload_files"],278)
        self.assertEqual(a["mode"],"metadata_inventory")
        self.assertFalse(a["payload_sha256_recomputed"])
        self.assertFalse(a["public_promotion"])
        self.assertTrue(a["national_and_extension_pointers_unchanged"])
        self.assertEqual(a["writes"],0)

    def test_hpt_increment_preserves_prior_audit(self):
        cov=read("coverage_status.json")
        current=cov["current_pinned_archive_inventory"]
        p=read("cms_hpt_enforcement_receipt_20261201.json")
        rec=p["archive"]["receipt"]
        self.assertEqual(rec,p["independent_readback"]["receipt"])
        expected=dict(current["consolidated_metadata_audit_for_278"]["totals"])
        expected["payload_files"]+=len(rec["files"])
        expected["payload_bytes"]+=rec["total_bytes"]
        expected["publisher_releases"]+=1
        expected["source_observations"]+=rec["summary"]["stored_rows"]
        self.assertEqual(current["consolidated_metadata_audit_for_280"]["totals"],expected)
        row=next(x for x in cov["sources"] if x["id"]=="FS-169")
        self.assertFalse(row["verified_private_receipt"]["public_promotion"])
        self.assertEqual(row["verified_private_receipt"]["stored_action_observations"],13355)

    def test_cmp_index_increment_preserves_hpt_audit_scope(self):
        cov=read("coverage_status.json")
        current=cov["current_pinned_archive_inventory"]
        p=read("cms_hpt_cmp_notice_index_receipt_20261201.json")
        rec=p["archive"]["receipt"]
        self.assertEqual(rec,p["independent_readback"]["receipt"])
        expected=dict(current["consolidated_metadata_audit_for_280"]["totals"])
        expected["payload_files"]+=len(rec["files"])
        expected["payload_bytes"]+=rec["total_bytes"]
        expected["publisher_releases"]+=1
        expected["source_observations"]+=rec["summary"]["stored_rows"]
        self.assertEqual(current["consolidated_metadata_audit_for_282"]["totals"],expected)
        self.assertEqual(rec["summary"]["unresolved_document_references"],2)
        self.assertFalse(rec["public_promotion"])

    def test_public_notice_increment_preserves_282_audit(self):
        current=read("coverage_status.json")["current_pinned_archive_inventory"]
        p=read("cms_public_notices_archive_receipt_20261202.json")
        rec=p["archive"]["receipt"]
        self.assertEqual(rec,p["independent_readback"]["receipt"])
        expected=dict(current["consolidated_metadata_audit_for_282"]["totals"])
        expected["payload_files"]+=len(rec["files"])
        expected["payload_bytes"]+=rec["total_bytes"]
        expected["publisher_releases"]+=1
        expected["source_observations"]+=rec["summary"]["stored_rows"]
        self.assertEqual(current["consolidated_metadata_audit_for_284"]["totals"],expected)
        self.assertEqual(rec["summary"]["provider_names_retained"],0)
        self.assertFalse(rec["public_promotion"])

    def test_qcor_opo_increment_preserves_284_audit(self):
        current=read("coverage_status.json")["current_pinned_archive_inventory"]
        p=read("qcor_opo_archive_receipt_20261202.json")
        rec=p["archive"]["receipt"]
        self.assertEqual(rec,p["independent_readback"]["receipt"])
        expected=dict(current["consolidated_metadata_audit_for_284"]["totals"])
        expected["payload_files"]+=len(rec["files"])
        expected["payload_bytes"]+=rec["total_bytes"]
        expected["publisher_releases"]+=1
        expected["source_observations"]+=rec["summary"]["stored_rows"]
        self.assertEqual(current["consolidated_metadata_audit_for_286"]["totals"],expected)
        self.assertEqual(rec["summary"]["confirmed_property_links"],0)
        self.assertFalse(rec["public_promotion"])

    def test_wa_identity_increment_preserves_286_audit(self):
        current=read("coverage_status.json")["current_pinned_archive_inventory"]
        rec=read("wa_dshs_nursing_identity_archive_receipt_20261202.json")
        expected=dict(current["consolidated_metadata_audit_for_286"]["totals"])
        expected["payload_files"]+=len(rec["files"])
        expected["payload_bytes"]+=rec["total_bytes"]
        expected["publisher_releases"]+=1
        expected["source_observations"]+=rec["summary"]["stored_rows"]
        self.assertEqual(current["consolidated_metadata_audit_for_288"]["totals"],expected)
        self.assertFalse(rec["public_promotion"])
        self.assertEqual(rec["summary"]["confirmed_provider_links"],0)
        self.assertEqual(rec["summary"]["confirmed_property_links"],0)

    def test_cah_structured_increment_preserves_288_audit(self):
        current=read("coverage_status.json")["current_pinned_archive_inventory"]
        rec=read("qcor_cah_structured_archive_receipt_20261202.json")
        expected=dict(current["consolidated_metadata_audit_for_288"]["totals"])
        expected["payload_files"]+=len(rec["files"])
        expected["payload_bytes"]+=rec["total_bytes"]
        expected["publisher_releases"]+=1
        expected["source_observations"]+=rec["summary"]["stored_rows"]
        self.assertEqual(current["totals"],expected)
        self.assertEqual(rec["summary"]["historical_reduced_comparison"]["exact_reduced_tuple_multiset_overlap"],56226)
        self.assertFalse(rec["public_promotion"])
