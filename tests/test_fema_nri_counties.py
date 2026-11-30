import tempfile
import unittest
from pathlib import Path
from scripts import archive_fema_nri_counties as x, azure_source_archive as s

def row(**kw):
    out={k:None for k in x.FIELDS}
    out.update(OBJECTID=1,NRI_ID="county-one",STATE="Alabama",STATEABBRV="AL",STATEFIPS="01",
               COUNTY="Autauga",COUNTYTYPE="County",COUNTYFIPS="001",STCOFIPS="01001",NRI_VER="test edition",
               RISK_SCORE=0,RISK_RATNG="Very Low",EAL_VALB=0,AVLN_RISKS=-9999)
    out.update(kw);return out

class FEMACountyTests(unittest.TestCase):
    def test_roundtrip_and_missingness(self):
        rows=[row(),row(OBJECTID=2,NRI_ID="county-two",COUNTYFIPS="003",STCOFIPS="01003",RISK_SCORE=None)]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"projection.sqlite3"
            summary=x.project(rows,p)
            self.assertEqual(x.verify_projection(p,summary),2)
            self.assertEqual(summary["field_domain_screen"]["composite"]["score_states"],{"bounded_0_100":1,"missing":1})
            self.assertEqual(summary["field_domain_screen"]["AVLN"]["score_states"],{"out_of_range_literal":2})
            self.assertEqual(summary["facility_links"],0)
            self.assertNotIn("DRGT_EALB",x.FIELDS)
            self.assertFalse(summary["field_domain_screen"]["DRGT"]["building_loss_field_present"])
            self.assertEqual(summary["field_domain_screen"]["DRGT"]["building_loss_states"],{"not_provided_by_source":2})
    def test_bad_fips_duplicate_and_extra(self):
        with self.assertRaisesRegex(ValueError,"FIPS"):x.validate_row(row(STCOFIPS="1001"))
        with self.assertRaisesRegex(ValueError,"unique"):x.summarize([row(),row(OBJECTID=2)])
        with self.assertRaisesRegex(ValueError,"attribute scope"):x.validate_row(row(geometry={}))
        with self.assertRaisesRegex(ValueError,"numeric"):x.validate_row(row(RISK_SCORE=True))
        with self.assertRaisesRegex(ValueError,"numeric"):x.validate_row(row(RISK_SCORE=float("nan")))
    def test_no_mixed_edition(self):
        with self.assertRaisesRegex(ValueError,"mixed"):
            x.summarize([row(),row(OBJECTID=2,NRI_ID="county-two",COUNTYFIPS="003",STCOFIPS="01003",NRI_VER="different")])
    def test_archive_scope(self):
        base=s.prefix_for(x.KEY,"a"*64)
        self.assertEqual(s.safe(base+"/files/projection.sqlite3"),base+"/files/projection.sqlite3")
        with self.assertRaises(ValueError):s.safe(base+"/files/raw.json")
    def test_metadata_schema(self):
        d={"name":"NRI_Counties_Prod","objectIdField":"OBJECTID","geometryType":"esriGeometryPolygon",
           "maxRecordCount":2000,"editingInfo":{"lastEditDate":10},"fields":[
           {"name":n,"type":"esriFieldTypeOID" if n=="OBJECTID" else "esriFieldTypeString" if n in x.TEXT else "esriFieldTypeDouble"}
           for n in x.FIELDS]}
        self.assertEqual(len(x.metadata_contract(d)["fields"]),len(x.FIELDS))
        removed=d["fields"].pop()
        self.assertEqual(x.schema_differences(d),[{"field":removed["name"],"expected":removed["type"],"actual":"missing_or_unrecognized"}])
        with self.assertRaisesRegex(ValueError,"schema"):x.metadata_contract(d)
