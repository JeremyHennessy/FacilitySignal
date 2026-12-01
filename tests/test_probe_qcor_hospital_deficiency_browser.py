import unittest
from scripts import probe_qcor_hospital_deficiency_browser as m

class BrowserContractTests(unittest.TestCase):
    def test_exact_submit_only(self):
        self.assertEqual(m.choose_submit([" Reset ","Run Report"]),1)
        for labels in (["Reset"],["Run Report","Submit"],["Delete"]):
            with self.assertRaises(ValueError):m.choose_submit(labels)
    def test_duplicate_run_report_only_when_equivalent(self):
        control={"tag":"INPUT","type":"submit","name":"","disabled":False,"overrides":[],"handler":"return report();","same_form":True}
        self.assertEqual(m.choose_equivalent_submit(["Run Report","Run Report"],[control,dict(control)]),0)
        for changed in ({"handler":"other();"},{"disabled":True},{"overrides":["formaction"]},{"name":"other"},{"same_form":False}):
            with self.assertRaises(ValueError):
                m.choose_equivalent_submit(["Run Report","Run Report"],[control,{**control,**changed}])
        with self.assertRaises(ValueError):
            m.choose_equivalent_submit(["Run Report","Run Report"],[{**control,"handler":None}]*2)
    def test_control_diagnostic_label_boundary(self):
        self.assertEqual(m.safe_control_label("  Run   Report "), "Run Report")
        for label in ("https://example.test/secret","a"*61,"<script>","secret@example.test",""):
            self.assertIsNone(m.safe_control_label(label))
    def test_origin_boundary(self):
        self.assertTrue(m.allowed("https://qcor.cms.gov/Deficiency_Count_Hospitals"))
        for url in ("http://qcor.cms.gov/report","https://qcor.cms.gov.example.test/report","https://qcor.cms.gov:444/report","https://user@qcor.cms.gov/report"):
            self.assertFalse(m.allowed(url))
if __name__=="__main__":unittest.main()
