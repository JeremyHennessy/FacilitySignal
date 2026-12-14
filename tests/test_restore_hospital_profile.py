import json
import unittest
from scripts import restore_hospital_profile as h
from scripts.qualify_hospital_cost import MEASURES


class RestoreTests(unittest.TestCase):
    def test_guard(self):
        env = dict(GITHUB_REPOSITORY="JeremyHennessy/FacilitySignal", GITHUB_REF="refs/heads/main",
                   GITHUB_RUN_ID="123", GITHUB_RUN_ATTEMPT="1", GITHUB_SHA="a"*40, GITHUB_JOB="profile",
                   GITHUB_EVENT_NAME="push",
                   GITHUB_WORKFLOW_REF="JeremyHennessy/FacilitySignal/.github/workflows/hospital-profile-20261214.yml@refs/heads/main")
        h.trusted(env)
        for field, val in (("GITHUB_REF","refs/pull/617/merge"),("GITHUB_RUN_ATTEMPT","2"),
                           ("GITHUB_JOB","test"),("GITHUB_EVENT_NAME","workflow_dispatch"),
                           ("GITHUB_WORKFLOW_REF","different")):
            with self.assertRaises(ValueError):
                h.trusted({**env, field:val})
        self.assertEqual(len(h.profile_pins(json.loads(h.inv.LEDGER.read_bytes()))),8)
        with self.assertRaises(ValueError):
            h.inv.ReadOnlyAzure.create(None)

    def test_text_and_code_partition(self):
        self.assertEqual(h.alpha.label_text_state("00600","00600MAINTENANCE & REPAIRS"), "standard_text_candidate")
        for line, raw in (("00600","00600MAINTENANCE"),("00700","00600MAINTENANCE & REPAIRS"),
                          ("00600","00600MAINTENANCE & REPAIRS ADMIN"),
                          ("00600","00600maintenance and repairs\n"),("00601","00600MAINTENANCE & REPAIRS")):
            self.assertEqual(h.alpha.label_text_state(line,raw),"unresolved_code_or_text")
        found = {x:{} for x in h.alpha.cells.COORDS.values()}
        found["A:6:1"]["1"] = {"positive":1}
        out = h.alpha.cells.joined_coverage({"1","2"},found,{"1","2"},
                                           {("1","00600"):"standard_text_candidate"},strict_text=True)
        self.assertEqual(out["base_coordinate_coverage"]["A:6:1"],
                         {"standard_text_candidate":{"positive":1},"no_base_label":{"absent":1}})
        self.assertEqual(out["amounts_released"],0)

    def test_measure_states_aggregate_only(self):
        rows = [("not-selected","unprocessed")]+[(str(i),json.dumps(dict.fromkeys(MEASURES,v)))
                                                 for i,v in enumerate(["0", None, "-1","300001"])]
        states = h.alpha.measure_states(rows,{"0","1","2","3"})
        self.assertEqual(set(states),set(MEASURES))
        self.assertTrue(all(x==dict(zero=1,stored_null_unresolved=1,negative=1,positive=1) for x in states.values()))
        self.assertNotIn("300001",json.dumps(states))
        for bad in (rows[:-1], rows+[rows[-1]], [("3",'{}')]):
            with self.assertRaises(ValueError):
                h.alpha.measure_states(bad,{"0","1","2","3"})

    def test_seal_allows_counts_only(self):
        from scripts import seal_hospital_profile as s
        from scripts import profile_hospital_property_cells as c
        from scripts import audit_hospital_alpha_recovery as a
        people = {str(i) for i in range(6113)}
        cohort = {str(i) for i in range(3561)}
        found = {name:{} for name in c.COORDS.values()}
        empty = json.loads(json.dumps(c.joined_coverage(people,found,cohort,{})))
        profile = dict(report_period_rechecked=True,numeric_rows=a.TOTAL,report_keys=6113,shards=7,
                       source_sha256=a.SOURCE,row_values_exported=False,public_promotion=False,
                       worksheet_a_accounting={f"A:{i}:1+2=3":{"equal":6113} for i in range(6,11)},
                       period_and_code_coverage=empty,period_code_and_text_coverage=empty)
        result = dict(status="PRIVATE_AGGREGATE_PROFILE_ONLY",archive_sha256=a.SOURCE,
                      reports=6113,common_report_keys=4339,capacity_period_matches=3561,alpha_rows=a.ALPHA,
                      index_replayed=True,extension_replayed=True,alpha_member_replayed=True,
                      azure_writes=0,monetary_scale_qualified=False,facility_financial_attribution=False,
                      numeric_member_opened=False,raw_values_exported=False,native_accepted=False,
                      public_serving_allowed=False,archive_profile=profile,
                      retained_puf_measure_states={k:{"positive":3561} for k in MEASURES},
                      unreviewed_extra="not-for-export")
        direct = {name:{"positive":{"equal_decimal":3561}} for name in c.direct_cells().values()}
        profile["matched_report_parity"] = direct
        out = s.seal(result)
        self.assertEqual(out["matched_report_parity"], direct)
        name = "Contract Labor: Direct Patient Care"
        for bad in ({"positive":{"archive_zero":3561}}, {"positive":{"equal_decimal":3560}},
                    {"positive":{"private_key":3561}}, {"negative":{"equal_decimal":3561}}):
            with self.assertRaises(ValueError):
                s.seal_direct({**direct,name:bad},result["retained_puf_measure_states"])
        self.assertNotIn("not-for-export",json.dumps(out))
        self.assertEqual(out["amounts_released"],0)
        for change in ({"public_serving_allowed":True},{"common_report_keys":4338},{"numeric_member_opened":True}):
            with self.assertRaises(ValueError):
                s.seal({**result,**change})
        for invalid in ({"unreviewed":3561}, {"zero":3560,"positive":True}, {"zero":3500}):
            result["retained_puf_measure_states"][MEASURES[0]] = invalid
            with self.assertRaises(ValueError):
                s.seal(result)
