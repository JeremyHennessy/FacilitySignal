from unittest import TestCase
from datetime import datetime
from collections import Counter
from io import BytesIO
import json
import openpyxl
from scripts import audit_prtf_historical_scope as p


class HistoricalPRTF(TestCase):
    def test_emits_only_bounded_evidence(self):
        w=openpyxl.Workbook()
        ws=w.active
        ws.title="NotForOutput"
        ws.append(["Facility ID","Event ID","Inspection Date","Agency","UnknownPrivateHeading"])
        for day in (datetime(2020,1,18),"1/18/2020"):
            ws.append(["01L001","AAA-H1",day,"privateAgency","privateSample"])
        ws.append(["01L001","AAA","2020-01-18","privateAgency"])
        ws.append(["01L001","AAA","2023-07-01","privateAgency"])
        ws.append(["01L001","AAA",45231])
        ws.append(["1L001","AAA","2021-02-18"])
        ws.append(["01L001","=B2","2021-02-18"])
        raw=BytesIO()
        w.save(raw)
        a=p.inspect(raw.getvalue(),Counter({("01L001","AAA-H1","2020-01-18"):2}))
        first=a["sheets"][0]
        self.assertEqual((first["matched"],first["same_multiplicity"],first["exact_triples"]),(1,1,2))
        self.assertEqual(first["excluded_first_reason"],dict(provider=1,calendar=1,out_of_period=1,event=1))
        self.assertEqual(first["potential_authority_headers"],["agency"])
        for secret in ("privatesample","privateagency","notforoutput","unknownprivateheading","01L001","AAA"):
            self.assertNotIn(secret.lower(),json.dumps(a).lower())

    def test_ambiguous_header(self):
        for h in (["CCN","FacilityID","EventID","SurveyDate"],["CCN","SurveyDate"]):
            result = p.compare([h], Counter())
            self.assertEqual(result["status"],"AMBIGUOUS_OR_UNMATCHED_HEADER")
            self.assertNotIn("matched",result)
        with self.assertRaises(ValueError):
            p.key("01L001","A",datetime(2020,1,1,1))

    def test_reduced_event_grain(self):
        baseline = p.baseline()
        self.assertEqual((len(baseline),sum(baseline.values())),(600,2374))
