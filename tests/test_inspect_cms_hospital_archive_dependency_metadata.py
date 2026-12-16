import unittest
from scripts import inspect_cms_hospital_archive_dependency_metadata as m

class DependencyMetadataTests(unittest.TestCase):
    def test_public_reference_inventory(self):
        r = m.analyze(b'<script src="/provider-data/static/js/main.js" defer></script>'
                      b'<script src="https://example.org/lib.js?secret=not-retained" crossorigin></script>'
                      b'<link rel="stylesheet" href="/main.css"><script>inline_not_retained()</script>')
        self.assertEqual(r["dependency_counts"], {"script:other_origin":1,"script:same_origin":1,"stylesheet:same_origin":1})
        self.assertEqual(r["inline_script_count"],1)
        self.assertTrue(r["declared_dependencies"][1]["query_present"])
        self.assertNotIn("secret",str(r))
        self.assertNotIn("inline_not_retained",str(r))
        self.assertEqual(r["declared_dependencies"][1]["path"],"/lib.js")
    def test_unsafe_reference_shapes_withheld(self):
        for value in ("https://username:password@example.org/a.js","http://example.org/a.js",
                      "data:text/javascript,alert(1)","https://example.org/archive.zip",
                      "https://example.org:1234/a.js","https://example.org/a%20b.js"):
            with self.subTest(value=value):
                self.assertEqual(m.reference(value,"script"),{"kind":"script","status":"withheld_reference_shape"})
    def test_document_and_base_bounds(self):
        for body in (b"",b"<html></html>",b'<base href="https://example.org"><script src="/x.js"></script>',
                     b"x"*(m.MAX_HTML+1), b'<script src="/x.js"></script>'*(m.MAX_REFS+1)):
            with self.subTest(length=len(body)):
                with self.assertRaises(ValueError):
                    m.analyze(body)

if __name__ == "__main__":
    unittest.main()
