import unittest
from scripts.align_nursing_infrastructure_periods import classify_start, flags, period_state


class CitationTimingTests(unittest.TestCase):
    def test_multiple_organization_roles_are_not_multiple_citations(self):
        survey = "2024-02-29"
        before, after = "2024-02-28", "2024-03-01"
        for dates, state in [
            ([], "no_reported_organization_management_row"),
            ([None], "at_least_one_missing_start"),
            ([before,None,after], "at_least_one_missing_start"),
            ([before,after], "reported_starts_on_both_sides"),
            ([survey,after], "reported_starts_on_both_sides"),
            ([survey,before], "all_reported_starts_on_or_before_survey"),
            ([after,after], "all_reported_starts_after_survey")]:
            self.assertEqual(classify_start(survey, dates), state)
            self.assertEqual(classify_start(survey, dates[::-1]), state)

    def test_only_actual_closed_intervals_cover_survey(self):
        periods = [("2024-03-01","2024-06-30"),("2023-07-01","2023-12-31")]
        self.assertEqual(period_state("2023-06-30",periods),"before_earliest_period")
        self.assertEqual(period_state("2024-02-29",periods),"between_periods")
        self.assertEqual(period_state("2024-07-01",periods),"after_latest_period")
        self.assertEqual(period_state("2024-03-01",[]),"no_matched_report")
        for start,end in periods:
            for day in (start,end):
                self.assertEqual(period_state(day,periods),"within_one_period")
        for extra in (("2023-12-31","2024-02-01"),("2024-07-10","2024-07-01"),periods[0]):
            with self.assertRaises(ValueError):
                period_state("2024-03-01",periods+[extra])

    def test_cycle_and_flag_combinations_remain_independent(self):
        self.assertEqual(flags([17,"2","Y","Y","N","Y","N"]),
                         dict(inspection_cycle="2",standard_complaint_infection="YYN",idr_iidr="YN"))
        for invalid in ([4,"2","Y","Y","N","Y"], [8,"0","Y","N","N","Y","N"], [3,"2","N","N","","Y","N"]):
            with self.assertRaises(ValueError):
                flags(invalid)
