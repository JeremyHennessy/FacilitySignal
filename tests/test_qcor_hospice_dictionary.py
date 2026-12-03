import tempfile
import unittest
from pathlib import Path
import zipfile

from scripts import review_qcor_hospice_dictionary as d
from scripts import qualify_qcor_hospice_workbook as q


class DictionaryMetadataTests(unittest.TestCase):
    def fixture(self,p):
        with zipfile.ZipFile(p,"w") as z:
            z.writestr("word/document.xml",f'<w:document xmlns:w="{q.W[1:-1]}"><w:body>'
              '<w:p><w:r><w:t>CCN</w:t><w:tab/><w:t>Provider identifier</w:t></w:r></w:p>'
              '<w:p><w:r><w:t>Survey date</w:t><w:br/><w:t>Reporting date</w:t></w:r></w:p>'
              '<w:p><w:r><w:t>Example user@example.test</w:t></w:r></w:p>'
              '</w:body></w:document>')

    def test_preserve_label_delimiters_and_withhold_contact_shape(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"d.docx";self.fixture(p)
            a=d.extract(p)
            self.assertEqual(a["paragraph_count"],3)
            self.assertEqual(a["paragraphs"][0]["text"],"CCN\tProvider identifier")
            self.assertEqual(a["paragraphs"][1]["text"],"Survey date\nReporting date")
            self.assertIsNone(a["paragraphs"][2]["text"])
            self.assertEqual(a["withheld_paragraphs"],1)

    def test_reject_unpinned_document(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"d.docx";self.fixture(p)
            with self.assertRaises(ValueError): d.review(p)
