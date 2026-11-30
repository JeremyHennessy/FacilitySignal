import csv,io,sqlite3,tempfile,unittest
from pathlib import Path
from scripts import archive_mn_institutional_equipment as m

class MNEquipmentTests(unittest.TestCase):
    def fixture(self,kind):
        fields=m.source.SCOPES[kind]["headers"];row=dict.fromkeys(fields,"")
        row["Asset_Number"]="00123";row["Location_City"]="Minneapolis";row["Location_Zip"]="55401"
        if kind=="mn-boiler":row.update(Business_Name="Example Hospital",Location_Address1="10 Main St",Asset_Type="Boiler",Asset_Use="Heating",Last_Inspection_Date="11/01/2025",Expiration_Date="11/01/2026",Year_Built="2001",Serial_Number="PRIVATE_SERIAL",Owner_Name="PRIVATE_OWNER",MAWP="PRIVATE_SPEC")
        else:row.update(BusinessName="Example Hospital",SiteAddr="10 Main St",Status="A",ExpirationDate="11/01/2026",Install_Year="2001",Elevator_Use="Passenger",Owner_Name="PRIVATE_OWNER",Speed="PRIVATE_SPEC")
        f=io.StringIO();w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerow(row);w.writerow(row);f.seek(0)
        return f
    def test_private_projection_and_recovery(self):
        idx={m.frs.identity("Example Hospital","10 Main St","Minneapolis","MN","55401"):[("hospital","MN","240001"),("hospital","MN","240002")]}
        for kind in m.KEYS:
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as d:
                rows,pairs,screen=m.scan(kind,self.fixture(kind),idx);out=Path(d)/"p.sqlite3";s=m.project(kind,rows,pairs,out)
                self.assertEqual(screen["input_rows"],2);self.assertEqual(s["stored_rows"],2);self.assertEqual(s["repeated_asset_number_rows"],1);self.assertEqual(s["ambiguous_source_rows"],2)
                self.assertEqual(s["confirmed_current_compliance"],0);self.assertEqual(m.recover(kind,out,s),2)
                for token in (b"PRIVATE_",b"Example Hospital",b"10 Main St"):self.assertNotIn(token,out.read_bytes())
                with sqlite3.connect(out) as db:db.execute("DELETE FROM provider_candidates")
                with self.assertRaises(ValueError):m.recover(kind,out,s)
    def test_no_fuzzy_and_no_partial_address(self):
        idx={m.frs.identity("Example Hospital","10 Main Street","Minneapolis","MN","55401"):[("hospital","MN","240001")]}
        with self.assertRaises(ValueError):m.scan("mn-boiler",self.fixture("mn-boiler"),idx)
