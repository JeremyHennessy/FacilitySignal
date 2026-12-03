"""FS-021: bounded public CLIA 2567 workbook qualification.

Separate laboratory identifier namespace, aggregate evidence only. One official
workbook request, no raw workbook/rows/narratives in artifacts or private writes.
Do not retry an access denial or infer current certification/compliance.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import tempfile
from urllib.parse import urljoin
from urllib.request import Request, build_opener, HTTPRedirectHandler
import zipfile

import openpyxl

from build_combined import require
from collect_qcor_hospital import survey_date
from scripts.probe_qcor_hospital import normalized
from scripts.qualify_qcor_provider import ALIASES

ROOT = Path(__file__).resolve().parents[1]
REPORT = "https://qcor.cms.gov/CLIA_2567_Reports"
WORKBOOK = "https://qcor.cms.gov/downloadCLIA2567"
MAX_PAGE = 5_000_000
MAX_BYTES = 350_000_000
MAX_EXPANDED = 2_000_000_000
MAX_ROWS = 1_500_000
IDENTIFIER = re.compile(r"[0-9]{2}D[0-9]{7}\Z")
CLIA_HEADERS = {"clia", "cliaid", "clianumber", "cliano", "cliaidentificationnumber",
                "cliacertificationnumber", "cliacertificatenumber", "cliaidnumber"}
REQUIRED = {"clia_id", "event", "date", "tag", "kind"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.href = None
        self.parts = []
        self.matches = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href = dict(attrs).get("href")
            self.parts = []

    def handle_data(self, data):
        if self.href is not None:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.href is not None:
            caption = " ".join("".join(self.parts).split())
            if caption.casefold() == "download full clia 2567 dataset (excel/xlsx)":
                self.matches.append(urljoin(REPORT, self.href))
            self.href = None
            self.parts = []


def resolve_download(raw):
    require(0 < len(raw) <= MAX_PAGE, "report page byte bound")
    parser = Links()
    parser.feed(raw.decode("utf-8", errors="strict"))
    parser.close()
    require(parser.matches and set(parser.matches) == {WORKBOOK},
            "missing, changed or ambiguous official CLIA workbook link")
    return WORKBOOK


def request(url, accept):
    require(url in {REPORT, WORKBOOK}, "unapproved source URL")
    return build_opener(NoRedirect()).open(
        Request(url, headers={"Accept": accept, "User-Agent": "FacilitySignal source qualification"}),
        timeout=180)


def acquire(path):
    with request(REPORT, "text/html") as response:
        require(response.geturl() == REPORT and response.status == 200
                and response.headers.get_content_type() == "text/html", "report response")
        url = resolve_download(response.read(MAX_PAGE + 1))
    digest = hashlib.sha256()
    n = 0
    with request(url, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") as response:
        require(response.geturl() == WORKBOOK and response.status == 200, "workbook response")
        with path.open("xb") as stream:
            while chunk := response.read(1024 * 1024):
                n += len(chunk)
                require(n <= MAX_BYTES, "workbook byte bound")
                digest.update(chunk)
                stream.write(chunk)
        meta = {"url": url, "report_url": REPORT, "bytes": n, "sha256": digest.hexdigest(),
                "retrieved_at": datetime.now(timezone.utc).isoformat()}
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        names = [x.filename for x in infos]
        require(len(infos) <= 2000 and len(names) == len(set(names))
                and sum(x.file_size for x in infos) <= MAX_EXPANDED
                and "xl/workbook.xml" in names, "workbook inventory")
        require(all(not n.startswith("/") and ".." not in n.split("/") and "\\" not in n for n in names)
                and all(not x.flag_bits & 1 for x in infos), "unsafe ZIP")
        require(not any("vbaproject" in n.lower() or n.lower().startswith("xl/externallinks/")
                        for n in names), "active or external workbook content")
    return meta


def header_mapping(header):
    require(0 < len(header) <= 80 and all(isinstance(x, str) and 0 < len(x) <= 150
            and not any(ord(c) < 32 for c in x) for x in header), "header shape")
    keys = [normalized(x) for x in header]
    require(all(keys) and len(keys) == len(set(keys)), "ambiguous headers")
    aliases = {"clia_id": CLIA_HEADERS, **{k: ALIASES[k] for k in ("event", "date", "tag", "kind")}}
    result = {}
    for role, names in aliases.items():
        hits = [i for i, key in enumerate(keys) if key in names]
        require(len(hits) <= 1, "ambiguous field role")
        if hits:
            result[role] = hits[0]
    return result


def classify(row, mapping):
    def get(role):
        index = mapping[role]
        return row[index] if index < len(row) else None

    identifier = get("clia_id")
    require(isinstance(identifier, str) and IDENTIFIER.fullmatch(identifier.strip()) is not None,
            "clia_identifier_shape")
    identifier = identifier.strip()
    event = get("event")
    event = "" if event is None else str(event).strip().upper()
    require(0 < len(event) <= 32 and re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*", event),
            "event_identifier_shape")
    try:
        day = survey_date(get("date"))
    except ValueError:
        raise ValueError("survey_date_shape") from None
    tag = get("tag")
    tag = "" if tag is None else str(tag).strip().upper()
    kind = get("kind")
    kind = "" if kind is None else str(kind).strip().casefold()
    require(not tag or re.fullmatch(r"[A-Z][0-9]{4}", tag), "tag_shape")
    require(bool(tag) or not kind, "tag_missing_with_type")
    row_kind = ("memo" if kind == "memo" or re.fullmatch(r"[A-Z]0000", tag)
                else "nonmemo_tag" if tag else "no_tag_reported")
    return identifier, event, day, row_kind


def inspect(path):
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        require(len(workbook.worksheets) == 1, "sheet count")
        sheet = workbook.worksheets[0]
        sheet.reset_dimensions()
        iterator = iter(sheet.iter_rows(values_only=True))
        header = tuple(next(iterator, ()))
        mapping = header_mapping(header)
        require({"event", "date", "tag", "kind"} <= set(mapping), "unrecognized report header")
        ready = set(mapping) == REQUIRED
        # Keep counts only. No identifier or narrative literals are emitted.
        row_counts = Counter()
        rejects = Counter()
        providers, events, tagged = set(), set(), set()
        n = blank = 0
        field_presence = [0] * len(header)
        for ordinal, row in enumerate(iterator, 2):
            require(ordinal <= MAX_ROWS + 1, "row bound")
            if not any(v is not None and v != "" for v in row):
                blank += 1
                continue
            n += 1
            if len(row) > len(header):
                rejects["extra_columns"] += 1
                continue
            for i, value in enumerate(row):
                if value is not None and value != "":
                    field_presence[i] += 1
            if not ready:
                rejects["explicit_clia_identifier_header_unresolved"] += 1
                continue
            try:
                identifier, event, day, kind = classify(row, mapping)
            except ValueError as exc:
                rejects[str(exc)] += 1
                continue
            providers.add(identifier)
            key = (identifier, event, day)
            events.add(key)
            if kind == "nonmemo_tag":
                tagged.add(key)
            row_counts[kind] += 1
        stored = sum(row_counts.values())
        require(n == stored + sum(rejects.values()), "population reconciliation")
        return {"status": "STRUCTURED_CONTRACT_QUALIFIED" if ready and stored and not rejects else "OPEN",
                "source_id": "FS-021", "source_scope": "CLIA 2567", "identifier_namespace": "CLIA",
                "header": list(header), "columns": len(header), "field_presence_nonblank": field_presence,
                "mapping": {key: header[i] for key, i in mapping.items()},
                "mapping_complete": ready, "input_rows": n, "blank_rows": blank,
                "qualified_in_memory_rows": stored, "rejected_rows": sum(rejects.values()),
                "reject_reasons": dict(rejects), "row_kinds": dict(row_counts),
                "distinct_clia_identifiers": len(providers), "source_scoped_event_keys": len(events),
                "event_keys_with_nonmemo_tags": len(tagged),
                "event_keys_without_nonmemo_tags": len(events - tagged),
                "retained_row_level_records": 0, "retained_narratives": 0,
                "confirmed_facility_associations": 0, "azure_writes": 0, "public_promotion": False,
                "scope": "Aggregate structural evidence only; no current compliance, certificate validity, "
                         "unique properties, CCN equivalence, corrections or privacy clearance inferred."}
    finally:
        workbook.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, required=True)
    args = parser.parse_args()
    require(not args.audit.exists() and not args.audit.resolve().is_relative_to(ROOT),
            "fresh external audit path required")
    stage = "publisher_transport"
    try:
        with tempfile.TemporaryDirectory(prefix="qcor-clia-") as tmp:
            path = Path(tmp) / "source.xlsx"
            meta = acquire(path)
            stage = "structural_qualification"
            result = inspect(path)
        result.update(source=meta, publisher_workbook_downloads=1, reuse_review="pending")
        with args.audit.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write("\n")
        print("FACILITYSIGNAL_QCOR_CLIA_QUALIFICATION", json.dumps(result, sort_keys=True), flush=True)
        require(result["status"] == "STRUCTURED_CONTRACT_QUALIFIED", "source anomalies require review")
    except Exception:
        parser.exit(1, "CLIA qualification stopped at " + stage + "; no raw source values emitted.\n")


if __name__ == "__main__":
    main()
