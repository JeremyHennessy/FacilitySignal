import json,tempfile,unittest
from datetime import datetime
from pathlib import Path
import openpyxl
from scripts import qualify_qcor_hha_fields as q

class HHAFields(unittest.TestCase):
    def test_prior_pin(self):
        self.assertEqual(q.validate_prior()["rows"],95789)
    def test_literal_guards(self):
        self.assertEqual(q.category("Complaint",q.SURVEY_TYPES),("Complaint","recognized_literal"))
        self.assertEqual(q.category("arbitrary unqualified text",q.SURVEY_TYPES),(None,"unqualified_literal"))
        self.assertEqual(q.category(" Complaint ",q.SURVEY_TYPES),(None,"unqualified_literal"))
        self.assertEqual(q.state("NY"),("NY","qualified_postal_code"))
        self.assertEqual(q.state("arbitrary"),(None,"unqualified_literal"))
    def test_exact_header_and_retained_shape_only(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.xlsx";b=openpyxl.Workbook();w=b.active;w.append(q.HEADER)
            w.append(["330001","HELD NAME","HELD STREET","HELD CITY","NY","00000","1","E1",datetime(2026,1,1),"Complaint","G0123","HELD DESCRIPTION","Standard","HELD NARRATIVE",None,None,None])
            w.append(["330001","HELD NAME","HELD STREET","HELD CITY","NY","00000","1","E1",datetime(2026,1,1),"unknown literal","G0000","HELD DESCRIPTION","Memo",None,None,None,None])
            b.save(p);b.close()
            rows=[];a=q.qualify(p,rows.append)
            self.assertEqual(a["source_observations"],2)
            self.assertEqual(a["row_kinds"],{"nonmemo_tag":1,"memo":1})
            self.assertEqual(a["survey_type_status"],{"recognized_literal":1,"unqualified_literal":1})
            self.assertEqual(a["source_scoped_event_keys"],1)
            self.assertFalse(a["survey_authority_field_present"]);self.assertFalse(a["correction_fields_present"])
            self.assertEqual(a["retained_row_level_records"],0)
            for forbidden in ("HELD NAME","HELD STREET","HELD DESCRIPTION","HELD NARRATIVE","unknown literal"):
                self.assertNotIn(forbidden,json.dumps(a));self.assertNotIn(forbidden,str(rows))
            self.assertEqual(rows[0][6],"Complaint");self.assertEqual(rows[1][6],None)
    def test_changed_header_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.xlsx";b=openpyxl.Workbook();b.active.append(list(q.HEADER)+["UNREVIEWED EXTRA"]);b.save(p);b.close()
            with self.assertRaises(ValueError):q.qualify(p)


class ReportDiagnostic(unittest.TestCase):
    def test_report_only_never_fetches_workbook(self):
        from unittest.mock import patch
        from email.message import Message
        from io import BytesIO
        class Response(BytesIO):
            status=200
            def geturl(self):return q.REPORT
            headers=Message()
        raw=b'<a href="/downloadHHA2567">Download full HHA 2567 dataset (Excel/XLSX)</a>'
        with patch.object(q.q,"request",return_value=Response(raw)) as call:
            out=q.report_diagnostic()
        self.assertEqual(out["status"],"REPORT_LINK_VERIFIED")
        self.assertEqual(out["publisher_workbook_requests"],0)
        call.assert_called_once_with(q.REPORT,"text/html")
    def test_denial_is_reported_without_retry(self):
        from unittest.mock import patch
        from urllib.error import HTTPError
        with patch.object(q.q,"request",side_effect=HTTPError(q.REPORT,403,"Forbidden",None,None)) as call:
            out=q.report_diagnostic()
        self.assertEqual(out["http_status"],403)
        self.assertFalse(out["retry_permitted"])
        self.assertEqual(out["publisher_workbook_requests"],0)
        call.assert_called_once_with(q.REPORT,"text/html")

    def test_safe_link_metadata_distinguishes_path_and_caption(self):
        actual=q.link_metadata('<a href="/downloadHHA2567?private=123">Download full HHA 2567 dataset (Excel/XLSX)</a>')
        self.assertEqual(len(actual),1);self.assertTrue(actual[0]["caption_exact_contract"]);self.assertTrue(actual[0]["has_query"])
        self.assertEqual(actual[0]["bounded_path"],"/downloadHHA2567");self.assertFalse(actual[0]["exact_expected_url"]);self.assertNotIn("private",str(actual))

    def test_static_workbook_path_metadata_never_fetches(self):
        raw='<a href="/documents/HHA%20Survey%20Reports.xlsx">Download full HHA 2567 dataset (Excel/XLSX)</a>'
        meta=q.link_metadata(raw)[0];self.assertTrue(meta["static_xlsx_path"]);self.assertEqual(meta["bounded_path"],"/documents/HHA%20Survey%20Reports.xlsx")
        bad=q.link_metadata(raw.replace("/documents/","/documents/../"))[0];self.assertFalse(bad["static_xlsx_path"])
        self.assertIsNone(bad["bounded_path"])

    def test_exact_current_link_admission(self):
        q.validate_current_link_pin()
        caption="Download full HHA 2567 dataset (Excel/XLSX)"
        for href in (q.CURRENT_PATH,q.CURRENT_URL):
            self.assertEqual(q.current_download(f'<a href="{href}">{caption}</a>'),q.CURRENT_URL)
        for href in ("/downloadHHA2567","/documents/another.xlsx",q.CURRENT_PATH+"?x=1","https://example.com"+q.CURRENT_PATH,"/documents/../"+q.CURRENT_PATH.rsplit("/",1)[-1]):
            with self.assertRaises(ValueError):q.current_download(f'<a href="{href}">{caption}</a>')
        with self.assertRaises(ValueError):q.current_download(f'<a href="{q.CURRENT_PATH}">{caption}</a><a href="{q.CURRENT_PATH}">{caption}</a>')
