import csv
import io
import unittest
from scripts import reconstruct_nursing_citation_members as n


class OriginalMembers(unittest.TestCase):
    def setUp(self):
        self.provider = {"name":'Facility "Example", East',"state":"AZ","ccn":"000123"}
        self.rows = ["2026-07-20","Health","F0012","Category","Text, with comma","C",
                     "Deficient, provider has plan of correction","source_reports_plan",None,"blank"]
        self.context = {"Provider Address":"2 Main","City/Town":"Sample","ZIP Code":"01234",
                        "Survey Footnote":"","Location":"2 Main,Sample,AZ,01234","Processing Date":"2026-10-01",
                        **dict(zip(n.FIELDS,("1","Y","Y","N","N","Y")))}

    def test_native_header_order_and_literal_quoting(self):
        fields = n.literal_fields("health_citations",self.provider,self.rows,self.context)
        self.assertEqual(fields[7],"")
        self.assertEqual(fields[11],"0012")
        self.assertEqual(fields[15],"")
        self.assertEqual(fields[16:22],("1","Y","Y","N","N","Y"))
        raw = n.line(fields)
        self.assertTrue(raw.startswith(b'"000123","Facility ""Example"", East","2 Main","Sample","AZ","01234",'))
        self.assertEqual(tuple(next(csv.reader(io.StringIO(raw.decode())))),fields)
        self.assertTrue(raw.endswith(b"\r\n"))

    def test_family_and_post_release_date(self):
        self.context.pop("Survey Footnote")
        self.context["Tag Version"] = "New"
        self.rows[1:3]=["Fire Safety","K0101"]
        self.rows[8:10]=["2026-11-01","after_release"]
        fields = n.literal_fields("fire_citations",self.provider,self.rows,self.context)
        self.assertEqual(fields[10:12],("0101","New"))
        self.assertEqual(fields[15],"2026-11-01")
        with self.assertRaises(ValueError):
            n.literal_fields("health_citations",self.provider,self.rows,self.context)
        self.rows[9] = "on_or_before_release"
        with self.assertRaises(ValueError):
            n.literal_fields("fire_citations",self.provider,self.rows,self.context)

    def test_ambiguous_or_lossy_fields(self):
        for index, value in ((9,"invalid_iso"),(9,"non_iso_uninterpreted"),(2,"0012"),(2,"F123")):
            row = list(self.rows)
            row[index] = value
            with self.assertRaises(ValueError):
                n.literal_fields("health_citations",self.provider,row,self.context)
        self.context["Provider Name"]="different"
        with self.assertRaises(ValueError):
            n.literal_fields("health_citations",self.provider,self.rows,self.context)
