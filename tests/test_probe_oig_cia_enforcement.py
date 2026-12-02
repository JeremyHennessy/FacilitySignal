import contextlib
import io
import unittest
from scripts.probe_oig_cia_enforcement import qualify, batch, ContractError

def fixture(page=1, tag="CIA Reportable Events", date="Sept. 15, 2026", total=101):
    first=(page-1)*20+1
    last=min(page*20,total)
    rows=f"<h2>PRIVATE TITLE {page}</h2><p>{date}</p><ul><li>{tag}</li></ul>"*(last-first+1)
    return f"<html><body><p>Showing {first}–{last} of {total} actions</p><p>Sorted by date</p>{rows}</body></html>".encode()

class EnforcementTests(unittest.TestCase):
    def test_first_page(self):
        r=qualify(fixture(),1)
        self.assertEqual(r["page_observations"],20)
        self.assertEqual(r["target_tag_partition"],{"reportable_only":20})
        self.assertNotIn("PRIVATE",str(r))
        self.assertEqual(r["retained_rows"],0)
    def test_cross_tags_not_duplicate_actions(self):
        r=qualify(fixture(6,"CMP and Affirmative Exclusions Stipulated Penalties and Material Breaches"),6)
        self.assertEqual(r["page_observations"],1)
        self.assertEqual(sum(r["publisher_tags"].values()),2)
        self.assertEqual(r["target_tag_partition"],{"stipulated_only":1})
    def test_both_target_tags(self):
        r=qualify(fixture(6,"CIA Reportable Events Stipulated Penalties and Material Breaches"),6)
        self.assertEqual(r["target_tag_partition"],{"both_target_tags":1})
    def test_catalog_drift(self):
        with self.assertRaisesRegex(ContractError,"page_range"):
            qualify(fixture(total=100),1)
    def test_unknown_or_duplicate(self):
        for value in ("Unknown tag","COVID-19","CIA Reportable Events CIA Reportable Events"):
            with self.assertRaises(ContractError):
                qualify(fixture(6,value),6)
    def test_invalid_date_and_range(self):
        with self.assertRaisesRegex(ContractError,"date_domain"):
            qualify(fixture(6,date="Sept. 99, 2026"),6)
        with self.assertRaises(ContractError):
            qualify(fixture(6),7)
    def test_batch_reconciles_and_stops(self):
        seen=[]
        def fetch(n):
            seen.append(n)
            return qualify(fixture(n),n)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            r=batch(fetch)
        self.assertEqual(seen,list(range(1,7)))
        self.assertEqual(r["page_observations"],101)
        self.assertFalse(r["distinct_actions_established"])
        self.assertNotIn("PRIVATE",out.getvalue())
        seen.clear()
        def fail(n):
            seen.append(n)
            raise ContractError("stop")
        with self.assertRaises(ContractError):
            batch(fail)
        self.assertEqual(seen,[1])
