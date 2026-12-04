import copy
import unittest

from scripts import regulatory_blob_delivery as d
from scripts import extend_transplant_rhc_private_delivery as e
from scripts import regulatory_pages_deployment as pages
from scripts import hha_public_admission as admission


def index(specs):
    private = {d.HOSPICE_NAME, d.HHA_FACTUAL_NAME, d.ICF_2567_NAME, d.ASC_2567_NAME, *e.CANDIDATES}
    return {"format_version": 1, "domain": d.DOMAIN,
            "scope": "overlapping source observations; not unique inspections, facilities or current compliance",
            "packs": {k: {"archive": {"path": k + ".zip", "bytes": 10, "sha256": "a" * 64},
                          "qualification": {"manifest_sha256": v[0], "source_observations": v[1],
                            "shards": v[4], "summary": {"publication_status": "CANDIDATE_NOT_APPROVED"} if k in private else {}}}
                      for k, v in specs.items()},
            "source_observations": sum(v[1] for v in specs.values()), "shards": sum(v[4] for v in specs.values())}


def live_manifest(specs):
    return {"release": admission.RELEASE, "receipt_sha256": admission.RECEIPT,
            "files": [{"origin": "verified-regulatory-blob", "path": "web/" + k + "/manifest.json",
                       "sha256": v[0], "bytes": 10} for k, v in specs.items()],
            "source_observations": sum(v[1] for v in specs.values()),
            "regulatory_files": sum(v[4] + 1 for v in specs.values())}


class TransplantRhcPrivateDeliveryTests(unittest.TestCase):
    def test_exact_receipts(self):
        for name, count, shards in [(d.TRANSPLANT_2567_NAME, 6634, 48), (d.RHC_2567_NAME, 16481, 43)]:
            q = e.proof(name)
            self.assertEqual(q["source_observations"], count)
            self.assertEqual(q["shards"], shards)
            self.assertEqual(len(q["projected_fields"]), 15)
            self.assertFalse(q["public_promotion"])

    def test_complete_append_and_prior_equality(self):
        old, new = index(d.twentyseven_private_specs()), index(d.twentynine_private_specs())
        e.compare(old, new)
        self.assertEqual(len(new["packs"]), 29)
        self.assertEqual(new["source_observations"], 4996893)
        self.assertEqual(new["shards"], 3899)
        for name in old["packs"]:
            changed = copy.deepcopy(new)
            changed["packs"][name]["archive"]["sha256"] = "b" * 64
            with self.assertRaises(ValueError):
                e.compare(old, changed)

    def test_reject_partial_and_public_status(self):
        for name in e.CANDIDATES:
            partial = dict(d.twentynine_private_specs())
            del partial[name]
            with self.assertRaises(ValueError):
                d.validate_index(index(partial))
            for key, value in [("summary", {"publication_status": "APPROVED"}),
                               ("manifest_sha256", "b" * 64)]:
                changed = index(d.twentynine_private_specs())
                changed["packs"][name]["qualification"][key] = value
                with self.assertRaises(ValueError):
                    d.validate_index(changed)

    def test_storage_boundary(self):
        prefix = d.PREFIX + "/" + "a" * 64 + "/files/"
        for name in e.CANDIDATES:
            self.assertEqual(d.safe_name(prefix + name + ".zip"), prefix + name + ".zip")
        with self.assertRaises(ValueError):
            d.safe_name(prefix + "unqualified.zip")

    def test_public_guard_retains_25_and_rejects_private_extensions(self):
        self.assertEqual(len(pages.live_manifest_pins(live_manifest(d.twentyfive_private_specs()))), 25)
        for specs in (d.twentyseven_private_specs(), d.twentynine_private_specs()):
            with self.assertRaisesRegex(ValueError, "unqualified live regulatory manifest scope"):
                pages.live_manifest_pins(live_manifest(specs))


if __name__ == "__main__":
    unittest.main()
