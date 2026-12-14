from hashlib import sha256
from unittest import TestCase
from unittest.mock import patch
import random

from scripts import hospital_statement_projection as p


class StatementProjection(TestCase):
    def test_coordinate_order(self):
        header = p.header()
        self.assertEqual(header["cells"][-1], ["S300002","01100","00400"])
        self.assertNotIn(["S300002","01200","00400"], header["cells"])
        self.assertEqual(len(set(p.NAMES) & set(p.hp.PROPERTY)), 0)
        self.assertEqual(set(p.NAMES) | set(p.hp.PROPERTY), set(p.hp.ORDER))

    def test_trial_balance(self):
        self.assertEqual(p.subtotal(-100, 15, -85), "equal")
        self.assertEqual(p.subtotal(0, 1, 1), "equal")
        self.assertEqual(p.subtotal(0, -1, 1), "disagrees")
        for i in range(3):
            a = [0, 0, 0]
            a[i] = None
            self.assertEqual(p.subtotal(*a), "incomplete")

    def test_numeric_scope(self):
        self.assertIsNone(p.number(None))
        self.assertEqual(p.number("0"), 0)
        self.assertEqual(p.number("-11.00"), -11)
        for wrong in ("", "1.09", "nan", "1e1", 1.0, False, " 0", "1,000", "9007199254740992", "0\n"):
            with self.assertRaises((ValueError, RuntimeError, AssertionError)):
                p.number(wrong)

    def test_read_only(self):
        r = object.__new__(p.Reader)
        r.bind(p.prop.PROJECTION)
        for action in (lambda: r.blob(r.obj), lambda: r.list(r.payload),
                       lambda: r.create(r.reserved), lambda: r.delete_probe(r.complete)):
            with self.assertRaises((ValueError, RuntimeError, AssertionError)):
                action()
        env = dict(GITHUB_REPOSITORY="JeremyHennessy/FacilitySignal", GITHUB_REF="refs/heads/main",
                   GITHUB_RUN_ID="42", GITHUB_RUN_ATTEMPT="1", GITHUB_SHA="f"*40,
                   GITHUB_WORKFLOW_REF=p.WORKFLOW, GITHUB_JOB="evaluate", GITHUB_EVENT_NAME="push")
        self.assertEqual(p.trusted(env)[0], "bootstrap-42-1")
        for key, bad in (("GITHUB_JOB","test"), ("GITHUB_REF","refs/heads/test"),
                         ("GITHUB_RUN_ATTEMPT","2"), ("GITHUB_EVENT_NAME","pull_request"),
                         ("GITHUB_WORKFLOW_REF","wrong")):
            with self.assertRaises((ValueError, RuntimeError, AssertionError)):
                p.trusted({**env, key:bad})

    def test_anchored_projection(self):
        cohort, _ = p.source.scope()
        policy = p.prop.policy()
        proof = policy["proofs"][1]
        rng = random.Random(2552)
        columns = []
        for name in p.NAMES:
            counts = proof["counts"]["states"][name]
            values = [v for state, v in [("negative","-9.00"), ("zero","0"), ("positive","21"), ("absent",None)]
                      for _ in range(counts.get(state, 0))]
            rng.shuffle(values)
            columns.append(values)
        rows = [[r["report_key"], list(v)] for r,v in zip(cohort,zip(*columns, strict=True),strict=True)]
        doc = dict(order=list(p.NAMES), checks=p.EXPECTED_CHECKS, records=rows)

        def test(data):
            raw = p.hp.encode(data)
            proof["parts"][1]["bytes"] = len(raw)
            with patch.object(p.prop, "policy", return_value=policy), patch.object(p.prop, "RESERVED",sha256(raw).hexdigest()):
                return p.evaluate(raw)

        payload, result = test(doc)
        derived = p.hp.decode(payload)
        self.assertEqual(set(derived), set(p.header())|{"records"})
        self.assertEqual(len(derived["records"]), 3561)
        self.assertEqual(result["populated"], 61138)
        self.assertEqual(sum(sum(x.values()) for x in result["trial_balance"].values()), 17805)
        self.assertEqual(derived["records"][0][0], [cohort[0][k] for k in p.hp.KEYS])
        self.assertNotIn("records", result)
        for bad in [dict(doc,extra=True), dict(doc,order=list(reversed(p.NAMES))), dict(doc,checks={}),
                    dict(doc,records=rows[1:]), dict(doc,records=[rows[1]]+rows[1:]),
                    dict(doc,records=[[rows[0][0],rows[0][1][1:]]]+rows[1:]),
                    dict(doc,records=[[rows[0][0],["0"]*22]]+rows[1:])]:
            with self.assertRaises((ValueError,RuntimeError,AssertionError)):
                test(bad)
