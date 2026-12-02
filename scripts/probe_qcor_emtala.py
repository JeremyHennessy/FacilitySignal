"""Bounded QCOR EMTALA workbook qualification: aggregate evidence only."""
import hashlib
import json
import os
import re
import tempfile
import unittest
import zipfile
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.error import HTTPError

import openpyxl
from scripts.probe_qcor_hospital import request, allowed

URL = "https://qcor.cms.gov/downloadEMTALA2567"
REPORT = "https://qcor.cms.gov/reportEMTALA.jsp"
MAX_BYTES = 96 * 1024 * 1024
MAX_EXPANDED = 512 * 1024 * 1024
MAX_ROWS = 150000
MAX_COLS = 64
ALIASES = {
    "ccn": {"ccn", "cmscertificationnumber", "cmscertificationnumberccn"},
    "state": {"state", "stateterritory", "usstateorterritory"},
    "event": {"surveyeventid", "surveyeventidentifier"},
    "date": {"surveydate", "dateofcmssurvey"},
    "survey_type": {"surveytype"},
    "tag": {"deficiencytag", "deficiencytags"},
    "description": {"deficiencydescription", "deficiencydescriptions"},
    "tag_type": {"deficiencytagtype", "tagtype"},
}
REQUIRED = {"ccn", "state", "event", "date", "tag"}

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def normalized(v):
    return re.sub(r"[^a-z0-9]", "", str(v).lower()) if isinstance(v, str) else ""

def columns(values):
    roles = {}
    for i, v in enumerate(values):
        for key, aliases in ALIASES.items():
            if normalized(v) in aliases:
                need(key not in roles, "ambiguous recognized header")
                roles[key] = i
    return roles if REQUIRED <= roles.keys() else None

def present(v):
    return v is not None and v != ""

def identifier(v, ccn=False):
    if ccn and isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 999999:
        v = str(v).zfill(6)
    return v if isinstance(v, str) and re.fullmatch(r"[A-Z0-9]{6}", v) else None

def survey_day(v):
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, str) and len(v) <= 32:
        for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"):
            try:
                return datetime.strptime(v, fmt).date().isoformat()
            except ValueError:
                pass
    return None

def profile_rows(rows):
    roles = None
    header_row = None
    counts, present_counts, groups, ccns = Counter(), Counter(), Counter(), set()
    years = Counter()
    for ordinal, values in enumerate(rows, 1):
        need(ordinal <= MAX_ROWS, "worksheet row limit")
        need(len(values) <= MAX_COLS, "worksheet column limit")
        if not any(present(v) for v in values):
            continue
        if roles is None:
            if ordinal <= 10:
                roles = columns(values)
            if roles is not None:
                header_row = ordinal
            else:
                counts["nonblank_before_header"] += 1
            continue
        need(columns(values) is None, "repeated recognized header")
        counts["source_rows"] += 1
        def get(key):
            pos = roles.get(key)
            return values[pos] if pos is not None and pos < len(values) else None
        for key in roles:
            present_counts[key] += present(get(key))
        ccn = identifier(get("ccn"), True)
        event = identifier(get("event"))
        state = get("state")
        state = state if isinstance(state, str) and re.fullmatch(r"[A-Z]{2}", state) else None
        day = survey_day(get("date"))
        for key, v in (("ccn", ccn), ("event", event), ("state", state), ("date", day)):
            if v is None:
                counts[key + "_unqualified"] += 1
        if ccn:
            ccns.add(ccn)
        if day:
            years[day[:4]] += 1
        if ccn and event and state and day:
            groups[(ccn, state, event, day)] += 1
        tag = get("tag")
        if not present(tag):
            counts["tag_missing"] += 1
        elif isinstance(tag, str) and re.fullmatch(r"A[0-9]{4}", tag):
            counts["single_a_tag_literal"] += 1
        elif isinstance(tag, str) and re.fullmatch(r"A[0-9]{4}(?:,\s*A[0-9]{4})+", tag):
            counts["comma_separated_a_tag_literal"] += 1
        else:
            counts["other_tag_literal"] += 1
    if roles is None:
        return {"recognized": False, "nonblank_rows": counts["nonblank_before_header"]}
    need(counts["source_rows"] > 0, "empty recognized sheet")
    return {
        "recognized": True, "header_row": header_row,
        "recognized_role_positions": roles, "counts": dict(counts),
        "field_present": dict(present_counts),
        "distinct_qualified_ccn_literals": len(ccns),
        "complete_event_groups": len(groups),
        "rows_in_complete_event_groups": sum(groups.values()),
        "repeated_event_group_rows_beyond_first": sum(n-1 for n in groups.values()),
        "parsed_date_year_counts": dict(sorted(years.items())),
    }

def download(path):
    n = 0
    h = hashlib.sha256()
    with request(URL, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") as response:
        need(allowed(response.geturl()) == URL, "unexpected final export URL")
        declared = response.headers.get("Content-Length")
        if declared is not None:
            need(declared.isdecimal() and int(declared) <= MAX_BYTES, "declared size limit")
        with path.open("xb") as f:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                n += len(chunk)
                need(n <= MAX_BYTES, "download limit")
                h.update(chunk)
                f.write(chunk)
        need(declared is None or n == int(declared), "content length mismatch")
    need(zipfile.is_zipfile(path), "not an XLSX ZIP")
    with zipfile.ZipFile(path) as z:
        members = z.infolist()
        need(len(members) <= 2000 and len({m.filename for m in members}) == len(members), "ZIP member limit or duplicates")
        need(sum(m.file_size for m in members) <= MAX_EXPANDED, "expanded size limit")
        need("xl/workbook.xml" in z.namelist(), "missing workbook")
    return {"bytes": n, "sha256": h.hexdigest()}

def main():
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix="qcor-emtala-") as temp:
        path = Path(temp) / "source.xlsx"
        meta = download(path)
        book = openpyxl.load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            need(0 < len(book.worksheets) <= 10, "sheet count limit")
            results = []
            for idx, sheet in enumerate(book.worksheets, 1):
                sheet.reset_dimensions()
                result = profile_rows(sheet.iter_rows(values_only=True))
                results.append({"sheet_ordinal": idx, **result})
            need(sum(x["recognized"] for x in results) == 1, "expected one recognized sheet")
        finally:
            book.close()
        print("FACILITYSIGNAL_EMTALA_PROBE", json.dumps({
            "status": "STRUCTURAL_PASS", "report": REPORT, "download": meta,
            "retrieved_at": datetime.now(timezone.utc).isoformat(), "sheets": results,
            "retained_source_rows": 0, "azure_writes": 0, "public_promotion": False,
            "scope": "Single retrieved workbook digest only; no publisher edition stability claim, row-level retention, property linkage, deduplication, current compliance or narrative processing."
        }, sort_keys=True))

class Fixtures(unittest.TestCase):
    def test_native_groups_and_no_row_output(self):
        rows = [
            ("CCN", "State/Territory", "Survey Event ID", "Survey Date", "Deficiency Tag", "Statement of Deficiency Text"),
            ("010001", "AL", "ABCD11", "01/02/2025", "A2400", "SECRET_NARRATIVE"),
            (10001, "AL", "ABCD11", "01/02/2025", "A2406, A2407", "SECRET_NARRATIVE"),
            ("bad", "AL", "ABCD11", None, None, "SECRET_NARRATIVE"),
        ]
        result = profile_rows(rows)
        self.assertEqual(result["counts"]["source_rows"], 3)
        self.assertEqual(result["complete_event_groups"], 1)
        self.assertEqual(result["rows_in_complete_event_groups"], 2)
        self.assertEqual(result["counts"]["ccn_unqualified"], 1)
        self.assertEqual(result["counts"]["comma_separated_a_tag_literal"], 1)
        for secret in ("SECRET_NARRATIVE", "010001", "ABCD11"):
            self.assertNotIn(secret, json.dumps(result))
    def test_missing_required_header(self):
        self.assertFalse(profile_rows([("CCN", "Survey Date")])["recognized"])
    def test_ambiguous_header(self):
        with self.assertRaises(ValueError):
            columns(("CCN", "CMS Certification Number"))

if __name__ == "__main__":
    try:
        main()
    except HTTPError as exc:
        print("FACILITYSIGNAL_EMTALA_PROBE_FAILED", "HTTPError", exc.code)
        raise SystemExit(1) from None
    except Exception as exc:
        print("FACILITYSIGNAL_EMTALA_PROBE_FAILED", type(exc).__name__)
        raise SystemExit(1) from None
