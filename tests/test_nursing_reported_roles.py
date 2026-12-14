import os
import unittest
from unittest.mock import Mock, patch
from scripts import reconcile_nursing_reported_roles as r
from scripts import readback_nursing_reported_roles as rr


class ReportedRoleTests(unittest.TestCase):
    def test_date(self):
        self.assertEqual(r.association("since 01/25/2012"), "2012-01-25")
        self.assertEqual(r.association("since 02/29/2024"), "2024-02-29")
        self.assertIsNone(r.association("NO DATE PROVIDED"))
        for v in ("", "since 29/10/2024", "since 02/29/2023", "since 10/02/2026", "01/25/2012"):
            with self.subTest(v=v), self.assertRaises(ValueError):
                r.association(v)

    def test_share_semantics(self):
        for role in r.old.PERCENT_ROLES:
            self.assertEqual(r.percentage(role, "5%"), (5,"reported_percent"))
            self.assertEqual(r.percentage(role, "100%"), (100,"reported_percent"))
            self.assertEqual(r.percentage(role, "NO PERCENTAGE PROVIDED"), (None,"not_provided"))
            for invalid in ("NOT APPLICABLE","0%","4%","101%","50","50.0%",""):
                with self.assertRaises(ValueError):
                    r.percentage(role, invalid)
        for other in ("operational/managerial control","direct ownership interest","adp of the snf"):
            self.assertEqual(r.percentage(other,"NOT APPLICABLE"),(None,"not_applicable"))
            with self.assertRaises(ValueError):
                r.percentage(other,"50%")

    def test_edition_scope(self):
        directory, members, periods = r.references()
        self.assertEqual((len(directory),len(members)), (14686,10227))
        self.assertTrue(members < directory)
        self.assertEqual(sum(map(len,periods.values())),13408)
        self.assertFalse(r.receipt()["public_promotion"])

    def test_null_is_not_a_group(self):
        keys = {("AL","010001"),("AL","010002")}
        data = dict(groups=[["1","example",1]], members=[["010001","AL",None],["010002","AL","1"]])
        self.assertEqual(r.chain_keys(data,keys), {("AL","010002")})
        data["members"][0][2] = "1"
        with self.assertRaises(ValueError):
            r.chain_keys(data,keys)

    def test_temporal_relation(self):
        for dt, expected in [(None,"start_unreported"),("2023-12-31","began_before_period"),
                             ("2024-01-01","began_within_period"),("2024-12-31","began_within_period"),
                             ("2025-01-01","began_after_period")]:
            self.assertEqual(r.temporal_state(dt,"2024-01-01","2024-12-31"),expected)

    def test_only_pinned_archive_can_be_read(self):
        with patch.object(rr.ex,"read_small",return_value=({}, "pin", {})), patch.object(rr.ex,"fetch_verified") as fetch:
            with self.assertRaises(ValueError):
                rr.restore(Mock(),None)
            fetch.assert_not_called()

    def test_trust_and_separation(self):
        env = dict(GITHUB_REPOSITORY="JeremyHennessy/FacilitySignal", GITHUB_REF="refs/heads/main",
                   GITHUB_EVENT_NAME="push", GITHUB_JOB="roles", GITHUB_RUN_ATTEMPT="1",
                   GITHUB_RUN_ID="1", GITHUB_SHA="a"*40, GITHUB_WORKFLOW_REF=rr.WORKFLOW)
        rr.trusted(env)
        for key,val in [("GITHUB_JOB","profile"),("GITHUB_EVENT_NAME","pull_request"),
                        ("GITHUB_REF","refs/heads/other"),("GITHUB_WORKFLOW_REF","other"),("GITHUB_RUN_ATTEMPT","2")]:
            with patch.dict(os.environ,{**env,key:val},clear=True), patch.object(rr.inv,"ReadOnlyAzure") as client:
                with self.assertRaises(ValueError):
                    rr.main()
                client.assert_not_called()
