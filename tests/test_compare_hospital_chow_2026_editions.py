"""Regressions for a CMS edition comparison; no publisher rows in Git."""
import sys
from pathlib import Path
from unittest import TestCase
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from qualify_hospital_chow_q3_2026 import HEADER
from compare_hospital_chow_2026_editions import audit, classify_presence, compare, indexed

def row(buyer="00000000000000A", seller="00000000000000B", date="01/15/2018",
        name="TEST BUYER", event="CH", label="CHANGE OF OWNERSHIP"):
    values={"ENROLLMENT ID - BUYER":buyer,"ENROLLMENT ID - SELLER":seller,
            "CHOW TYPE CODE":event,"CHOW TYPE TEXT":label,"EFFECTIVE DATE":date,
            "ORGANIZATION NAME - BUYER":name}
    return tuple(values.get(x,"") for x in HEADER)

def data(*rows):
    return indexed(enumerate(rows,1))

class EditionComparison(TestCase):
    def test_row_order_not_a_revision(self):
        a,b=row(),row(date="01/16/2018")
        self.assertEqual(compare(data(a,b),data(b,a))["shared_identical_unique_keys"],2)

    def test_unmatched_in_source_does_not_overwrite_prior(self):
        a,b=row(),row(date="02/20/2019")
        first=data(a)
        d=compare(first,data(b))
        self.assertEqual((d["prior_only_provisional_keys"], d["later_only_provisional_keys"]), (1,1))
        self.assertEqual(d["later_only_keys_by_effective_year"], {"2019":1})
        self.assertEqual(len(first),1)
        self.assertEqual(d["same_ordered_pair_across_prior_only_and_later_only"],1)

    def test_roles_do_not_reverse(self):
        a,b=row(),row(buyer="00000000000000B",seller="00000000000000A")
        self.assertEqual(compare(data(a),data(b))["same_ordered_pair_across_prior_only_and_later_only"],0)

    def test_changed_fields_only_not_new_key(self):
        a,b=row(),row(name="TEST BUYER ")
        d=compare(data(a),data(b))
        self.assertEqual(d["shared_changed_unique_keys"],1)
        self.assertEqual(d["changed_fields_among_unique_shared_keys"],{"ORGANIZATION NAME - BUYER":1})
        self.assertEqual(d["later_only_provisional_keys"],0)

    def test_dup_key_never_first_wins_even_if_identical(self):
        a=row()
        d=compare(data(a,a),data(a))
        self.assertEqual(d["shared_ambiguous_keys"],1)
        self.assertEqual(d["shared_identical_unique_keys"],0)

    def test_reappearance_retains_gap(self):
        a,b=row(),row(date="02/20/2019")
        self.assertEqual(classify_presence([data(a,b),data(b),data(a,b)]),{"101":1,"111":1})

    def test_invalid_provisional_keys_fail_closed(self):
        for item in (row(buyer="123"), row(date="02/30/2018"),
                     row(event="CO"), row(date="1/15/2018")):
            with self.assertRaises(ValueError):
                data(item)

    def test_unpinned_archive_fails_before_unzip(self):
        with self.assertRaisesRegex(ValueError,"archive bytes"):
            audit(b"not a zip")
