import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from scripts import archive_nc_recommended_needs as a
from scripts import qualify_nc_recommended_needs as q

def fixture():
    area=[];i=2
    for typ,(ch,tab,count,units) in q.CONTRACT.items():
        for j in range(count):
            area.append((1,i,typ,"Example area "+str(j),ch,tab,str(units-count+1 if j==0 else 1),"January 15, 2027","February 1, 2027",a.UNIT[typ]))
            i+=1
    fac=[]
    for j in range(62):
        p,i=(2,j+2) if j<47 else (3,j-47+2)
        fac.append((p,i,"Example county "+str(j%35),f"{j:06d}",f"34-{j:04d}",str(7 if j<61 else 6),"dialysis_stations"))
    return area,fac

class TestArchive(unittest.TestCase):
    def test_project_restore(self):
        x,y=fixture()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"projection.sqlite3"
            s=a.project(x,y,p)
            self.assertEqual(s["stored_rows"],96)
            self.assertEqual(a.restore_projection(p,s),(34,62))
            with closing(sqlite3.connect(p)) as db:
                cols=[r[1] for r in db.execute("PRAGMA table_info(facility_recommendations)")]
                self.assertNotIn("name",cols)
                db.execute("UPDATE facility_recommendations SET county_literal='Changed' WHERE page=2 AND table_row=2")
                db.commit()
            with self.assertRaises(ValueError):a.restore_projection(p,s)
    def test_duplicate_or_wrong_units(self):
        x,y=fixture()
        with self.assertRaises(ValueError):a.summarize(x,y[:-1]+[y[0]])
        x[0]=(*x[0][:-1],"stations")
        with self.assertRaises(ValueError):a.summarize(x,y)
    def test_extraction_omits_name(self):
        x,y=fixture()
        t=[list(q.HEADER)]+[list(r[2:-1]) for r in x]
        t.append(["ESRD Facility Station Needs","See next table","9","8D","","",""])
        ts=[]
        for page in (2,3):
            table=[list(q.ESRD_HEADER)]
            table.extend([r[2],r[3],r[4],"Example institutional name",r[5]] for r in y if r[0]==page)
            if page==3:table.append(["Total 62 Facilities","","","","433"])
            ts.append(table)
        u,v=a.extract([t]+ts)
        self.assertEqual((len(u),len(v)),(34,62))
        self.assertNotIn("Example institutional name",str(v))
        ts[0][1][3]="Protected location"
        with self.assertRaises(ValueError):a.extract([t]+ts)

if __name__=="__main__":unittest.main()
