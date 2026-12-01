import sqlite3
import unittest
from scripts import private_facility_dossier as m

class DossierTests(unittest.TestCase):
    def test_exact_directory_keys_do_not_merge(self):
        a=("hospital","NY","000001");b=("hospital","NJ","000001");c=("nursing","NY","000001")
        providers={k:{"dataset":k[0],"state":k[1],"ccn":k[2]} for k in (a,b,c)}
        values={a:{"emergency_services":"reported_yes"}}
        fields={("hospital","emergency_services"):{"raw_header":"Emergency Services","meaning":"reported only","domain":{"Yes":"reported_yes"},"release":"2026-11-12","source_sha256":"a"*64}}
        obs={b:[{"edition":"epa-frs","relationship":"unconfirmed_candidate"}]}
        geo={c:{"candidate_county_fips":None}}
        x=m.build_profile(a,providers,values,fields,obs,geo)
        self.assertEqual(x["institutional"]["fields"][0]["value_state"],"reported_yes")
        self.assertEqual(x["candidate_evidence"]["status"],"not_observed_in_selected_archives")
        self.assertEqual(m.build_profile(b,providers,values,fields,obs,geo)["institutional"]["status"],"not_observed_in_selected_archives")
        self.assertEqual(m.build_profile(c,providers,values,fields,obs,geo)["geography"]["status"],"range_candidate_outcome")
        self.assertEqual(x["property_identity"],"unresolved")
        self.assertFalse(x["public_promotion"])
        with self.assertRaises(ValueError):m.build_profile(("hospital","NY","000002"),providers,values,fields,obs,geo)

    def test_program_counts_preserve_native_grain(self):
        db=sqlite3.connect(":memory:");self.addCleanup(db.close)
        db.executescript("CREATE TABLE registry(program_key TEXT,activity_location TEXT,reported_state TEXT);CREATE TABLE naics(program_key TEXT,activity_location TEXT,reported_code TEXT);CREATE TABLE historical_source_counts(program_key TEXT,activity_location TEXT,source_table TEXT,date_year_or_state TEXT,source_rows INTEGER);")
        db.executemany("INSERT INTO registry VALUES(?,?,?)",[("AB","C","NY"),("A","BC","NJ")])
        db.executemany("INSERT INTO naics VALUES(?,?,?)",[("AB","C","622110"),("A","BC","621111")])
        db.executemany("INSERT INTO historical_source_counts VALUES(?,?,?,?,?)",[("AB","C","X","2020",3),("A","BC","X","2020",9)])
        result=m.details(db,"epa-rcra",("AB","C"))
        self.assertEqual(result["reported_state"],"NY")
        self.assertEqual(result["reported_naics_codes"],["622110"])
        self.assertEqual(result["historical_source_table_counts"][0]["source_rows"],3)
        with self.assertRaises(ValueError):m.details(db,"epa-rcra",("ABC",""))
    def test_equipment_output_excludes_asset_number(self):
        db=sqlite3.connect(":memory:");self.addCleanup(db.close)
        db.execute("CREATE TABLE equipment(source_ordinal INTEGER,asset_number TEXT,reported_type TEXT,reported_use TEXT,reported_inspection_date TEXT,reported_expiration_date TEXT,reported_status TEXT,reported_year TEXT)")
        db.execute("INSERT INTO equipment VALUES(?,?,?,?,?,?,?,?)",(1,"RESTRICTED_ASSET","type","use","date","","","2020"))
        v=m.details(db,"mn-boiler",(1,))
        self.assertNotIn("asset_number",v)
        self.assertEqual(v["reported_type"],"type")
    def test_usgs_only_selected_codes(self):
        db=sqlite3.connect(":memory:");self.addCleanup(db.close)
        db.execute("CREATE TABLE structures(objectid INTEGER,reported_state TEXT,point_location_type INTEGER,admin_type INTEGER)")
        db.execute("INSERT INTO structures VALUES(?,?,?,?)",(1,"NY",1,None))
        self.assertEqual(m.details(db,"usgs-structures",(1,)),{"reported_state":"NY","point_location_type":1,"admin_type":None})

    def test_air_native_program_and_unresolved_date_grain(self):
        db=sqlite3.connect(":memory:");self.addCleanup(db.close)
        db.executescript("CREATE TABLE registry(program_key TEXT,reported_state TEXT);CREATE TABLE naics(program_key TEXT,reported_code TEXT);CREATE TABLE historical_source_counts(program_key TEXT,source_table TEXT,date_year_or_state TEXT,source_rows INTEGER);")
        db.execute("INSERT INTO registry VALUES(?,?)",("A","NY"))
        db.execute("INSERT INTO naics VALUES(?,?)",("A","622110"))
        db.executemany("INSERT INTO historical_source_counts VALUES(?,?,?,?)",[("A","ICIS-AIR_VIOLATION_HISTORY.csv","2020",3),("A","ICIS-AIR_VIOLATION_HISTORY.csv","date_review",2)])
        v=m.details(db,"epa-icis-air",("A",))
        self.assertEqual(v["reported_state"],"NY")
        self.assertEqual(len(v["historical_source_table_counts"]),2)
        self.assertNotIn("current_compliance",v)
        self.assertIn("not distinct incidents",m.LIMITS["epa-icis-air"])
        with self.assertRaises(ValueError):m.details(db,"epa-icis-air",("A","X"))

    def test_annual_emission_native_rows_and_missingness(self):
        db=sqlite3.connect(":memory:");self.addCleanup(db.close)
        cols=m.echo.COLUMNS
        db.execute("CREATE TABLE emissions("+",".join(c+(" INTEGER" if c=="source_ordinal" else " TEXT") for c in cols)+")")
        rows=[(1,"R1","2020","EIS","P","1","LB","","","positive","qualified_calendar_year","documented"),
              (2,"R1","2020","EIS","P","2","LB","","","positive","qualified_calendar_year","documented"),
              (3,"R2","2021","E-GGRT","Q","0","Metric Tons","","","zero","qualified_calendar_year","unqualified")]
        db.executemany("INSERT INTO emissions VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",rows)
        grouped=m.annual_emission_index(db,{"R1","R2"})
        receipt={"source_sha256":"a"*64,"completion_receipt_sha256":"b"*64}
        x=m.annual_emission_section("R1",grouped,receipt)
        self.assertEqual([v["annual_emission"] for v in x["observations"]],["1","2"])
        self.assertEqual([v["source_ordinal"] for v in x["observations"]],[1,2])
        self.assertEqual(x["relationship"],"exact_FRS_registry_literal_via_unconfirmed_provider_candidate")
        self.assertEqual(m.annual_emission_section("R2",grouped,receipt)["observations"][0]["unit_state"],"unqualified")
        self.assertEqual(m.annual_emission_section("R3",grouped,receipt)["status"],"not_observed_in_selected_edition")
        with self.assertRaises(ValueError):m.annual_emission_index(db,{"R1"})


    def test_fixed_site_native_candidates_preserve_ambiguity_and_exclusions(self):
        db=sqlite3.connect(":memory:");self.addCleanup(db.close)
        cols=("source_ordinal","site_id","site_name","site_address","site_city","site_state","site_postal",
              "reported_location_type","reported_setting","reported_organization_id","reported_hours_text")
        db.execute("CREATE TABLE sites("+",".join(c+(" INTEGER" if c=="source_ordinal" else " TEXT") for c in cols)+")")
        rows=[(1,"H1","Example Clinic","10 Main St","Town","NY","01234","Permanent","Clinic","O1","40"),
              (2,"H2","Other Clinic","20 Main St","Town","NY","01234","Seasonal","Clinic","O2",""),
              (3,"H3","Third Clinic","PO Box 1","Town","NY","01234","Permanent","Clinic","O3","")]
        db.executemany("INSERT INTO sites VALUES(?,?,?,?,?,?,?,?,?,?,?)",rows)
        a=("hospital","NY","000001");b=("nursing","NY","000001")
        ident=m.frs.identity(*rows[0][2:7])
        matches,counts=m.fixed_site_candidates(db,{ident:[a,b]},{a,b},{"retained_columns":list(cols),"stored_rows":3})
        self.assertEqual(counts["site_observations_checked"],3)
        self.assertEqual(counts["matched_native_sites"],1)
        self.assertEqual(counts["ambiguous_native_sites"],1)
        self.assertEqual(counts["candidate_pairs"],2)
        self.assertEqual(counts["no_exact_candidate"],1)
        self.assertEqual(counts["ineligible_exact_text"],1)
        self.assertEqual({k for _,_,k,_ in matches},{a,b})
        self.assertEqual(matches[0][0:2],(1,"H1"))
        self.assertEqual(matches[0][3]["reported_hours_text"],"40")
        self.assertNotIn("site_address",matches[0][3])
        self.assertNotIn("site_name",matches[0][3])
        with self.assertRaises(ValueError):
            m.fixed_site_candidates(db,{ident:[a,b]},{a},{"retained_columns":list(cols),"stored_rows":3})
        db.execute("UPDATE sites SET reported_setting='Domestic violence shelter' WHERE source_ordinal=3")
        with self.assertRaises(ValueError):
            m.fixed_site_candidates(db,{ident:[a,b]},{a,b},{"retained_columns":list(cols),"stored_rows":3})

    def test_fixed_site_actual_directory_contract(self):
        # Actual pinned public files, not a fixture with invented git_blob fields.
        _,dir_pins=m.load_directories(m.ROOT)
        index,index_pins,_=m.frs.load_directory()
        eligible={key for keys in index.values() for key in keys}
        self.assertEqual(len(dir_pins),7)
        self.assertEqual(len(index_pins),5)
        self.assertNotIn("git_blob",dir_pins["hospital"])
        m.verify_fixed_site_directory_scope(index,index_pins,dir_pins,eligible)
        bad={**dir_pins,"hospital":{**dir_pins["hospital"],"sha256":"0"*64}}
        with self.assertRaises(ValueError):
            m.verify_fixed_site_directory_scope(index,index_pins,bad,eligible)
        with self.assertRaises(ValueError):
            m.verify_fixed_site_directory_scope(index,index_pins,dir_pins,eligible|{("home-health","NY","000001")})
