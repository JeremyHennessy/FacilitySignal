import io, unittest, zipfile
from scripts.qualify_nei_facility_zip import inspect

def fixture(name="sample.csv", data="ID,Unit\n001,tons\n002,\n"):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z: z.writestr(name,data)
    return b.getvalue()

class TestNEI(unittest.TestCase):
    def test_counts_only(self):
        r=inspect(fixture())
        self.assertEqual(r["rows"],2)
        self.assertEqual(r["members"][0]["blank_cells_by_column"],[0,1])
        self.assertEqual(r["retained_rows"],0)
        self.assertNotIn("001",str(r["members"]))
    def test_bad_width(self):
        with self.assertRaises(ValueError): inspect(fixture(data="ID,Unit\n001\n"))
    def test_duplicate_header(self):
        with self.assertRaises(ValueError): inspect(fixture(data="ID,ID\n001,002\n"))
    def test_unsafe_member(self):
        with self.assertRaises(ValueError): inspect(fixture(name="../sample.csv"))
    def test_unexpected_member(self):
        with self.assertRaises(ValueError): inspect(fixture(name="sample.txt"))
