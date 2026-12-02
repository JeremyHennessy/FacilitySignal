import unittest
from scripts.probe_wa_dshs_nursing_ccn import compare, directory, FIELD, TYPE, ContractError

def row(t,c,n=1):
    return {"attributes":{TYPE:t,FIELD:c,"n":n}}
def payload(*rows):
    return {"features":list(rows)}

class CandidateTests(unittest.TestCase):
    def test_single(self):
        self.assertEqual(compare(payload(row("NF","123456")),{"123456":1},1)["single_directory_candidate"],1)
    def test_dispositions(self):
        p=payload(row("NF","123456"),row("NF","123457"),row("NF","123458",2),row("NF","123459"),row("NF",None),row("NF","A12345"),row("IM","123456"))
        c=compare(p,{"123456":2,"123458":1,"123459":1},8)
        self.assertEqual(c,{"IM_rows":1,"NF_rows":7,"missing":1,"multiple_directory_candidates":1,"multiple_state_observations":2,"no_directory_candidate":1,"other_format":1,"other_provider_type":1,"rows":8,"single_directory_candidate":1})
    def test_duplicate_group(self):
        with self.assertRaises(ContractError):
            compare(payload(row("NF","123456"),row("NF","123456")),{},2)
    def test_count_and_type(self):
        for p,n in [(payload(row("NF","123456")),2),(payload(row("NF","123456",True)),1),(payload(row("XX","123456")),1)]:
            with self.assertRaises(ContractError):
                compare(p,{},n)
    def test_bad_directory_digest(self):
        with self.assertRaises(ContractError):
            directory(b"{}")
    def test_no_unexpected_fields(self):
        with self.assertRaises(ContractError):
            compare({"features":[{"attributes":{TYPE:"NF",FIELD:"123456","n":1,"extra":"ignored"}}]}, {},1)
