import csv,sqlite3,tempfile,unittest
from pathlib import Path
from scripts import archive_hrsa_awarded_finance as m
from scripts import archive_hrsa_grant_cohorts as p

class FinanceTests(unittest.TestCase):
    def test_exact_cents_and_invalid(self):
        for raw,expected in [("0",(0,"zero")),("123.45",(12345,"positive")),
                             ("000.1",(10,"positive")),("",(None,"blank")),
                             ("-1",(None,"outside_nonnegative_cent_contract")),
                             ("1.001",(None,"outside_nonnegative_cent_contract")),
                             ("1,000",(None,"outside_nonnegative_cent_contract")),
                             ("9999999999999999",(None,"outside_supported_range"))]:
            self.assertEqual(m.money(raw),expected)
    def test_screening_linkage_and_restore(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);src=root/"src.csv";out=root/"private.sqlite3"
            fields=list(p.FIELDS)+[k for k in p.MATCH if k not in p.FIELDS]+[
                "Grantee Type Description","Financial Assistance","CCN","Unique Entity Identifier","Grant Number"]
            row={k:"" for k in fields}
            row.update({"Award Year":"2025","Grantee Name":"Example Hospital","Grantee Address":"12 Main St",
                        "Grantee City":"Albany","Grantee State Abbreviation":"NY","Grantee ZIP Code":"12201",
                        "Grantee Type Description":"Not for Profit Organization","Financial Assistance":"123.45",
                        "CCN":"010001","Unique Entity Identifier":"PRIVATEUEI","Grant Number":"PRIVATEGRANT"})
            variants=[row,{**row,"Grantee Type Description":"Individual"},
                      {**row,"Grantee Type Description":"Sole Proprietorship"},
                      {**row,"Financial Assistance":"-10"},
                      {**row,"CCN":"10001"},
                      {**row,"Grantee Name":"Not the hospital"},
                      {**row,"CCN":""},
                      {**row,"Award Year":"bad"},
                      {**row,"CCN":"999999"},
                      {**row,"Financial Assistance":"0"}]
            with src.open("w",newline="") as f:
                w=csv.writer(f);w.writerow(fields+[""])
                for r in variants:w.writerow([r[k] for k in fields])
            ident=m.frs.identity("Example Hospital","12 Main St","Albany","NY","12201")
            index={ident:[("hospital","NY","010001")]}
            rows,pairs,profile=m.scan(src,fields,index,len(variants))
            self.assertEqual([r[0] for r in rows],[1,5,6,7,9,10])
            self.assertEqual(profile["dispositions"],{"retained":6,"excluded_noninstitutional_or_unrecognized":2,
                                                    "excluded_amount_domain":1,"excluded_award_year_domain":1})
            self.assertEqual(pairs,[(1,"hospital","NY","010001"),(10,"hospital","NY","010001")])
            self.assertEqual([r[4] for r in rows],["unique_corroborated_candidate","invalid_ccn",
                "ccn_only_no_text_corroboration","missing_ccn","no_eligible_same_state_ccn",
                "unique_corroborated_candidate"])
            summary=m.project(rows,pairs,out);m.recover(out,summary)
            self.assertEqual(summary["zero_amount_rows"],1)
            self.assertEqual(summary["additional_unique_publisher_observations"],0)
            self.assertEqual(summary["confirmed_property_links"],0)
            for literal in (b"PRIVATEUEI",b"PRIVATEGRANT",b"Example Hospital",b"12 Main St",b"999999"):
                self.assertNotIn(literal,out.read_bytes())
            with sqlite3.connect(out) as db:db.execute("DELETE FROM provider_candidates")
            with self.assertRaises(ValueError):m.recover(out,summary)
    def test_ambiguous_ccn_is_not_a_candidate(self):
        ident=m.frs.identity("Example Hospital","12 Main St","Albany","NY","12201")
        index={ident:[("hospital","NY","010001"),("dialysis","NY","010001")]}
        row=dict(zip(p.MATCH,("Example Hospital","12 Main St","Albany","NY","12201")))
        row["CCN"]="010001"
        self.assertEqual(m.classify_ccn(row,index,m.make_code_index(index),"NY"),("ambiguous_corroboration",None))
    def test_receipt_key_and_scope(self):
        self.assertIn(m.KEY,m.storage.KEYS)
        self.assertNotIn("Individual",m.INSTITUTIONS)
        self.assertNotIn("Sole Proprietorship",m.INSTITUTIONS)
        self.assertNotIn("Partnership",m.INSTITUTIONS)
