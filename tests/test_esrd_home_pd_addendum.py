from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts import pack_esrd_home_pd_addendum as p


def encoded(x):
    return json.dumps(x).encode()


def fixture(ident, home="Yes", center="No"):
    return {"prvdr_num": ident, "prvdr_type_id": "7", "state_cd": "NY", "st_adr": "A", "city_name": "B", "zip_cd": "10000", p.HOME: home, p.CENTER: center}


def pinned(pages):
    return [(len(json.loads(x)), len(x), sha256(x).hexdigest()) for x in pages]


class HomePdAddendumTest(unittest.TestCase):
    def setUp(self):
        self.directory = {ident: {"state": "NY", "address": "a", "city": "b", "zip": "10000"} for ident in ("330001", "330002", "330003", "330004")}
        self.approved = {ident: {p.CENTER: {"state": state}} for ident, state in [("330001", "reported_no"), ("330003", "reported_yes"), ("330004", "not_available")]}
        self.pages = [[fixture("330001"), fixture("330002")], [fixture("330003", "No", "Yes"), fixture("330004", "Not Available", "Not Available")]]
        self.expected = {"330001": "reported_yes", "330003": "reported_no", "330004": "not_available"}

    def project(self, pages=None, pins=None, joints=None):
        pages = [encoded(x) for x in self.pages] if pages is None else pages
        return p._project(pages, pinned(pages) if pins is None else pins, self.directory, self.approved,
                          {state: 1 for state in self.expected.values()}, joints or {
                              ("reported_yes", "reported_no"): 1, ("reported_no", "reported_yes"): 1,
                              ("not_available", "not_available"): 1})

    def test_complete_only_existing_linkage_and_three_source_states(self):
        self.assertEqual(self.project(), self.expected)
        self.assertNotIn("330002", self.project())

    def test_exact_bytes_fail_before_second_page(self):
        pages = [encoded(x) for x in self.pages]
        with self.assertRaisesRegex(ValueError, "digest"):
            self.project([pages[0].replace(b'"NY"', b'"NJ"'), pages[1]], pinned(pages))
        for captured in (pages[:1], pages+[pages[-1]], iter(pages)):
            with self.assertRaisesRegex(ValueError, "in-memory pages"):
                self.project(captured, pinned(pages))

    def test_missing_duplicate_wrong_type_and_out_of_order_held(self):
        for invalid in [[], [fixture("330003"), fixture("330003", "No", "Yes")], [dict(fixture("330003"), prvdr_type_id="11")],
                        [fixture("330004", "Not Available", "Not Available"), fixture("330003", "No", "Yes")]]:
            with self.subTest(), self.assertRaises(ValueError):
                self.project([encoded(self.pages[0]), encoded(invalid)])

    def test_identity_center_and_unknown_state_never_fall_back(self):
        for invalid in [dict(fixture("330001"), state_cd="NJ"), dict(fixture("330001"), st_adr="C"),
                        fixture("330001", "Yes", "Yes"), fixture("330001", ""), fixture("330001", "0")]:
            with self.subTest(), self.assertRaises(ValueError):
                self.project([encoded([invalid, self.pages[0][1]]), encoded(self.pages[1])])

    def test_joint_drift_held_even_when_home_state_totals_unchanged(self):
        pages = [[fixture("330001", "No"), self.pages[0][1]],
                 [fixture("330003", "Yes", "Yes"), self.pages[1][1]]]
        with self.assertRaisesRegex(ValueError, "reconciliation"):
            self.project([encoded(x) for x in pages])

    def test_exact_canonical_release_contains_only_existing_ccn_state_tokens(self):
        directory = encoded({"source":"dialysis","release":"2026-10-28","row_count":4,
                             "records":[{"ccn":ident, **v} for ident,v in self.directory.items()]})
        directory_pin = sha256(directory).hexdigest()
        base = encoded({"registry":"iqies","period":p.PERIOD,"source_sha256":p.SOURCE,"dictionary_sha256":p.DICTIONARY,
                        "public_dialysis_sha256":directory_pin,"records":self.approved})
        pages = [encoded(page) for page in self.pages]
        with patch.multiple(p, DIRECTORY=directory_pin, BASE=sha256(base).hexdigest(), DIRECTORY_ROWS=4, APPROVED_ROWS=3,
                            PAGES=pinned(pages), STATES_OFFLINE={state:1 for state in self.expected.values()},
                            JOINT_OFFLINE={("reported_yes", "reported_no"):1, ("reported_no", "reported_yes"):1,
                                           ("not_available", "not_available"):1}):
            result = p.build_addendum(pages, directory, base)
            addendum = json.loads(result)
            self.assertEqual(addendum, {"format_version":1, "api_version":p.VERSION, "registry":"iqies","period":p.PERIOD,
                                        "field":p.HOME, "source_sha256":p.SOURCE,"dictionary_sha256":p.DICTIONARY,
                                        "public_dialysis_sha256":p.DIRECTORY,"approved_evidence_sha256":p.BASE,
                                        "records":self.expected})
            self.assertEqual(result,(json.dumps(addendum, sort_keys=True, separators=(",",":"))+"\n").encode("ascii"))
            with self.assertRaisesRegex(ValueError, "digest"):
                p.build_addendum(pages, directory, base+b" ")

    def test_closed_json_and_published_pin(self):
        raw = b'{"row":1,"row":2}'
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            p.checked_json(raw, len(raw), sha256(raw).hexdigest())
        root = Path(__file__).resolve().parents[1]
        pin = "b6fc6afc26efd139e8b4948913130ca161c20f42d5aaa20db8b9f2bc13f5f8b6"
        self.assertIn(f'const dialysisHomePdPin="{pin}";', (root/"web/pages.js").read_text())
        raw = (root/"web/dialysis-home-pd-evidence.json").read_bytes()
        self.assertEqual(len(raw), 52003)
        addendum = p.checked_json(raw, 52003, pin)
        baseline = p.checked_json((root/"web/dialysis-service-evidence.json").read_bytes(), 451056, p.BASE)
        fields = {"format_version":1, "api_version":p.VERSION, "registry":"iqies", "period":p.PERIOD,
                  "field":p.HOME, "source_sha256":p.SOURCE, "dictionary_sha256":p.DICTIONARY,
                  "public_dialysis_sha256":p.DIRECTORY, "approved_evidence_sha256":p.BASE}
        self.assertEqual({k:v for k,v in addendum.items() if k != "records"}, fields)
        self.assertEqual(set(addendum["records"]), set(baseline["records"]))
        self.assertEqual(Counter(addendum["records"].values()), p.STATES_OFFLINE)
        observed = Counter((s, baseline["records"][k][p.CENTER]["state"]) for k,s in addendum["records"].items())
        self.assertEqual(observed, p.JOINT_OFFLINE)
