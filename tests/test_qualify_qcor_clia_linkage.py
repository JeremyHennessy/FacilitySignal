import unittest
from scripts import qualify_qcor_clia_linkage as q


def row(o=2, ident="01D0001001", state="NY", status="qualified_postal_code"):
    return (o,ident,"E1","2020-01-01","D0001","nonmemo_tag",state,status)


class Lookup:
    def __init__(self,items):
        self.items=items
    def get(self,registry,key):
        if registry!="clia":
            raise AssertionError("wrong namespace")
        return self.items.get(key)


def item(state="NY",ordinal=4):
    return {"record":[ordinal,state],"directory_candidates":[]}


class CLIALinkage(unittest.TestCase):
    def test_pin(self):
        self.assertEqual(q.pinned()["summary"]["stored_rows"],187643)

    def test_exact_repeat_and_unmatched(self):
        rows=[row(),row(3),row(4,"01D0001002")]
        pairs,out=q.analyze(rows,Lookup({"01D0001001":item()}),3)
        self.assertEqual(out["association_states"],{"clia_registry_candidate":2,"no_clia_registry_candidate":1})
        self.assertEqual(out["distinct_registry_candidate_ordinals"],1)
        self.assertEqual(out["survey_event_keys_by_state"],{"clia_registry_candidate":1,"no_clia_registry_candidate":1})
        self.assertEqual(pairs[1],(3,"clia_registry_candidate",("clia",4)))
        self.assertIsNone(pairs[2][2])

    def test_conflicting_state_held(self):
        rows=[row(),row(3,state="NJ")]
        _,out=q.analyze(rows,Lookup({"01D0001001":item()}),2)
        self.assertEqual(out["association_states"],{"conflicting_workbook_state":2})
        self.assertEqual(out["multi_context_provider_keys"],1)

    def test_state_missing_or_mismatch(self):
        for rows,lookup,label in [
            ([row(state=None,status="missing")],Lookup({}),"unqualified_reported_state"),
            ([row()],Lookup({"01D0001001":item(None)}),"registry_state_unavailable"),
            ([row()],Lookup({"01D0001001":item("NJ")}),"registry_state_mismatch")]:
            with self.subTest(label=label):
                self.assertEqual(q.analyze(rows,lookup,1)[1]["association_states"],{label:1})

    def test_reject_wrong_namespace_or_directory_link(self):
        with self.assertRaises(ValueError):
            q.analyze([row(ident="010001")],Lookup({}),1)
        bad=item()
        bad["directory_candidates"]=[["hospital","NY","same_state"]]
        with self.assertRaises(ValueError):
            q.analyze([row()],Lookup({"01D0001001":bad}),1)

    def test_ordinal(self):
        with self.assertRaises(ValueError):
            q.analyze([row(3)],Lookup({}),1)
