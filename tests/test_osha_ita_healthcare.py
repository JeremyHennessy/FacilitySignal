import csv
import io
import unittest
from scripts import archive_osha_ita_healthcare as m

def data(i,**overrides):
    row={"id":str(i),"establishment_id":str(i),"state":"NY","naics_code":"622110","naics_year":"2022","year_filing_for":"2025",
         "total_hours_worked":"10000","total_dafw_cases":"2","total_djtr_cases":"1","total_other_cases":"3","no_injuries_illnesses":"1",
         **overrides}
    return [row[k] for k in m.FIELDS]

def stream(rows,header=m.FIELDS):
    s=io.StringIO(newline="");w=csv.writer(s);w.writerow(header);w.writerows(rows);s.seek(0);return s

class ITAAggregateTests(unittest.TestCase):
    def test_scope_paired_totals_and_small_group(self):
        rows=[data(i) for i in range(1,21)]+[data(21,naics_code="623110"),data(22,naics_code="624110"),data(23,naics_code="")]
        result=m.screen(stream(rows))
        self.assertEqual(result["source_rows_screened"],23)
        self.assertEqual(result["healthcare_submission_rows"],21)
        self.assertEqual(result["by_healthcare_subsector"]["622"]["paired_totals"],{"reported_employee_hours":"200000","reported_nonfatal_case_counts":120,"reported_days_away_restriction_transfer_cases":60})
        self.assertIsNone(result["by_healthcare_subsector"]["623"]["paired_totals"])
        self.assertEqual(result["source_row_identifiers_retained"],0)
    def test_repeated_establishment_and_bad_flags(self):
        rows=[data(1),data(2,establishment_id="1"),data(3,no_injuries_illnesses="2"),data(4,total_hours_worked="0"),data(5,total_other_cases="0.5")]
        result=m.screen(stream(rows))
        self.assertEqual(result["healthcare_rows_with_repeated_establishment_key"],2)
        self.assertEqual(result["by_healthcare_subsector"]["622"]["paired_metric_dispositions"],{"repeated_establishment_key":2,"flag_case_conflict":1,"nonpositive_hours":1,"missing_or_invalid_metric":1})
    def test_missing_and_zero_are_separate(self):
        self.assertEqual(m.numeric("0",True)[1],"valid")
        self.assertEqual(m.numeric("",True)[1],"missing")
        self.assertEqual(m.numeric("-1",True)[1],"unresolved_format")
    def test_duplicate_source_record_rejected(self):
        with self.assertRaises(ValueError):m.screen(stream([data(1),data(1)]))
    def test_wrong_year_and_missing_fields_rejected(self):
        with self.assertRaises(ValueError):m.screen(stream([data(1,year_filing_for="2024")]))
        with self.assertRaises(ValueError):m.screen(stream([data(1)],m.FIELDS[:-1]))
