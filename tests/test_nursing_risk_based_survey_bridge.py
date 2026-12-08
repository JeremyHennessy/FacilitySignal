import unittest
from scripts.verify_nursing_risk_based_survey_bridge import CCN, marked, reconcile

class RiskBasedSurveyBridgeTests(unittest.TestCase):
    def row(self, **values):
        return {CCN:"000012", "Survey Date":"9/28/2026","Health Survey Date":"2026-09-28",
                "Survey Footnote":"29","Type of Survey":"Health Standard","Survey Type":"Health",
                "Survey Cycle":"1","Inspection Cycle":"1","Standard Deficiency":"Y",
                "Complaint Deficiency":"Y","Processing Date":"2026-10-01",**values}

    def test_distinct_source_grains_and_overlapping_flags(self):
        s=marked([(7,self.row(State="NY"))],"summary")
        d=marked([(15,self.row())],"survey_dates")
        c=marked([(51,self.row(State="NY")),(52,self.row(State="NY",**{"Inspection Cycle":"2"})),
                  (53,self.row(State="NY",**{"Survey Footnote":""}))],"citations")
        self.assertEqual(len(c),1)
        self.assertEqual(len(next(iter(c.values()))),2)
        reconcile(c,d,s,{("000012","2026-09-28"):(15,1,"NY")})

    def test_fail_closed_on_publisher_types(self):
        for key,value in [("Survey Footnote","029"),("Type of Survey","Health Complaint"),("Survey Date","2026-02-29"),
                          ("Processing Date","2026-11-01"),(CCN,"12"),("Survey Cycle","4")]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                marked([(3,self.row(**{key:value}))],"survey_dates")
        with self.assertRaises(ValueError):
            marked([(2,self.row()),(3,self.row())],"survey_dates")

    def test_fail_closed_on_missing_mismatch_or_ambiguous_links(self):
        key=("000012","2026-09-28")
        s={key:[(7,1,"NY")]};d={key:[(15,1,None)]};c={key:[(50,1,"NY")]}
        for c1,d1,s1,delivered in [
            (c,d,{}, {key:(15,1,"NY")}),
            (c,d,s,{key:(16,1,"NY")}),
            (c,d,s,{key:(15,2,"NY")}),
            (c,d,s,{key:(15,1,"PA")}),
            ({key:[(50,1,"PA")]},d,s,{key:(15,1,"NY")}),
            ({("000012","2026-09-27"):[(50,1,"NY")]},d,s,{key:(15,1,"NY")}),
            (c,d,s,{})]:
            with self.subTest(key=key), self.assertRaises(ValueError):reconcile(c1,d1,s1,delivered)

if __name__=="__main__":unittest.main()
