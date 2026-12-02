import unittest
from types import SimpleNamespace
from scripts import qualify_wa_capital_headers as q
from scripts import probe_wa_nursing_capital_workbook as p
import zlib

def row(indices=range(9),formula=False):
    cells="".join(f'<c r="{chr(65+i)}1" t="s">'+("<f>secret</f>" if formula else "")+f'<v>{i}</v></c>' for i in indices)
    return ('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1">'+cells).encode()

class HeaderTests(unittest.TestCase):
    def test_classification_and_nonretention(self):
        vals=["Facility Name","State License","CCN","Adjusted Age","Square Footage","Beds","private sentinel","unknown","unknown2"]
        results=q.classify(row(),vals)
        self.assertEqual(len(results),9)
        self.assertEqual(results[0]["recognized_category"],"facility_name")
        self.assertEqual(results[4]["recognized_category"],"square_footage")
        self.assertIsNone(results[6]["recognized_category"])
        self.assertNotIn("private sentinel",str(results))
        self.assertEqual(set(results[6]),{"column","recognized_category","native_candidate_category","unclassified_domain"})
    def test_incomplete_header_and_formula(self):
        for raw in (row(range(8)),row(formula=True),row([1,2,3])):
            with self.assertRaises(p.ContractError):
                q.classify(raw,["x"]*9)
    def test_shared_string_crc(self):
        raw=b'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><si><t>Facility Name</t></si></sst>'
        obj=SimpleNamespace(compress_size=len(raw),file_size=len(raw),compress_type=0,CRC=zlib.crc32(raw))
        self.assertEqual(q.shared_strings(raw,obj),["Facility Name"])
        obj.CRC=0
        with self.assertRaises(p.ContractError):
            q.shared_strings(raw,obj)

    def test_native_candidates_distinguish_reimbursement_and_measurement(self):
        vals=["Nursing Facility","Medicaid Vendor No.","Adjusted Facility Age (years)","Gross Square Footage","Allowable Square Footage","Unallowable Square Footage","Licensed Beds","Square Footage Per Bed","sensitive sentinel 123"]
        got=q.classify(row(),vals)
        self.assertEqual([x["native_candidate_category"] for x in got],[
            "institution_name_candidate","medicaid_vendor_candidate","reimbursement_adjusted_age_candidate",
            "reported_area_candidate","allowable_area_candidate","unallowable_area_candidate",
            "licensed_beds_candidate","area_per_bed_candidate",None])
        self.assertNotIn("sensitive sentinel",str(got))
    def test_candidate_grammar_is_exact_not_substring(self):
        self.assertIsNone(q.native_label("private name licensed beds"))
        self.assertIsNone(q.native_label("2026"))
        self.assertEqual(q.native_label("Actual Facility Age"),"facility_age_unspecified_candidate")
        self.assertEqual(q.native_label("Depreciated Age"),"reimbursement_adjusted_age_candidate")
        self.assertEqual(q.native_label("Number of Beds"),"bed_count_unspecified_candidate")

    def test_unknown_header_domain_is_closed_and_nonidentifying(self):
        value="UNIQUEPRIVATE 987654 Adj. Age (yrs) / Gross SF %"
        domain=q.header_domain(value)
        self.assertEqual(domain["known_tokens"],["adj","age","gross","sf","yrs"])
        self.assertEqual(domain["unknown_token_count"],1)
        self.assertEqual(domain["numeric_token_count"],1)
        self.assertTrue(domain["has_slash"] and domain["has_parentheses"] and domain["has_percent"])
        self.assertNotIn("uniqueprivate",str(domain).casefold())
        self.assertNotIn("987654",str(domain))
        self.assertLessEqual(set(domain["known_tokens"]),q.HEADER_DOMAIN_TOKENS)
