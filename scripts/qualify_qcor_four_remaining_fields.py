"""Bounded omitted-field recovery for four retained QCOR source families.

Exact official source link, historical contract and source-specific identifier
shape. Aggregate receipt only. No row artifacts, Azure writes or public use.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import tempfile
from urllib.parse import urljoin
from urllib.request import Request, build_opener, HTTPRedirectHandler
import zipfile

import openpyxl
from build_combined import require
from scripts import qualify_qcor_expansion as q
from scripts import qualify_qcor_provider as provider
from scripts import qualify_qcor_transplant_rhc_fields as previous
from scripts.qualify_qcor_asc_fields import category, state, encoded, TAG_TYPES, FIELDS

ROOT = Path(__file__).resolve().parents[1]
# Exact old source lock / reduced archive / independently qualified baseline.
SPECS = {
    "fqhc": ("FS-027", "FQHC_2567_Reports", "downloadFQHC2567",
             "058bd6dbe8dafcb775d1c7eda09fb225197627b4a1a821d3906a65959a63c4ea",
             875, 483, 691, 45827861053, 5_000_000, 50_000_000, 10_000),
    "xray": ("FS-028", "X-Ray_Supplier_2567_Reports", "downloadXRAY2567",
             "1993d3954d0df88e8735343f117795fb1355a728b0f872feb37bcd28fe89d17e",
             751, 347, 418, 45826621964, 5_000_000, 50_000_000, 10_000),
    "prtf": ("FS-029", "PRTF_2567_Reports", "downloadPRTF2567",
             "a82e78cb58b6e94099190e353dfd7cf2405cf3f204d738eb3acdbc77e304ae9b",
             3458, 335, 987, 45827150713, 10_000_000, 100_000_000, 20_000),
    "corf": ("FS-030", "CORF_2567_Reports", "downloadCORF2567",
             "aa9157fb1c59901ab6a38c41aced4fe79a2093a6b238cb9715f7538904184239",
             1104, 118, 156, 45827150713, 5_000_000, 50_000_000, 10_000),
}
BASE = "https://qcor.cms.gov/"
BASE_HEADER = previous.HEADER[:13]
HEADERS = {key: BASE_HEADER + (("Statement of Deficiency Text (Part 1)",
                              "Statement of Deficiency Text (Part 2)",
                              "Statement of Deficiency Text (Part 3)") if key == "prtf"
                             else ("Statement of Deficiency Text",)) for key in SPECS}
LABELS = {"fqhc": "FQHC", "xray": "X-Ray Supplier", "prtf": "PRTF", "corf": "CORF"}
SURVEYS = previous.SURVEYS
enriched_kind = previous.enriched_kind

def prior(key, root=ROOT):
    sid, page, endpoint, digest, rows, providers, events, run, *_ = SPECS[key]
    lock = json.loads((root / "research/expanded_source_lock_20261126.json").read_text())
    rec = json.loads((root / "research/azure_extension_recovery_pin_20261126.json").read_text())["source_log_results"][sid]
    coverage = json.loads((root / "research/coverage_status.json").read_text())
    section = "qcor_provider_qualified_baselines" if key == "xray" else "qcor_expansion_qualified_baselines"
    cov = coverage[section][key]
    entries = [p for p in lock["expanded_sources"] if p["source_id"] == sid]
    require(len(entries) == 1, "exact prior source membership")
    p, a = entries[0], cov["audit"]
    require(p["sha256"] == rec["source_sha256"] == a["source"]["sha256"] == digest
            and p["qualified_rows"] == rec["rows"] == a["stored_rows"] == rows
            and rec["distinct_source_provider_keys"] == a["distinct_provider_keys"] == providers
            and rec["source_event_keys"] == a["distinct_survey_event_keys"] == events
            and rec["original_qualification_run"] == cov["run"] == run
            and p["url"] == a["source"]["url"] == BASE + endpoint
            and a["header"] == list(HEADERS[key]) and a["report_url"] == BASE + page,
            "exact historical reduced source pin")
    if key == "xray":
        require(provider.SOURCES[key] == (sid, BASE + page, BASE + endpoint, "X"), "exact separate long identifier namespace")
    else:
        require(q.report_spec(key) == (sid, page, LABELS[key]), "exact source namespace")
    return {"source_id": sid, "sha256": digest, "source_observations": rows,
            "provider_keys": providers, "event_keys": events, "qualification_run": run}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(key, url, accept):
    _, page, endpoint, *_ = SPECS[key]
    require(url in {BASE + page, BASE + endpoint}, "unapproved source URL")
    return build_opener(NoRedirect()).open(
        Request(url, headers={"Accept": accept, "User-Agent": "FacilitySignal source qualification"}),
        timeout=180)


def resolve(key, html):
    _, _, endpoint, *_ = SPECS[key]
    parser = q.Links()
    parser.feed(html)
    label = re.compile(r"Download full " + re.escape(LABELS[key]) + r" 2567 dataset\s*\(Excel/XLSX\)", re.I)
    urls = {urljoin(BASE + SPECS[key][1], href) for href, caption in parser.links if label.fullmatch(caption)}
    require(urls == {BASE + endpoint}, "exact single source-specific publisher link")
    return BASE + endpoint


def acquire(key, path):
    _, page, endpoint, _, _, _, _, _, limit, expanded, _ = SPECS[key]
    report = BASE + page
    with request(key, report, "text/html") as response:
        require(response.status == 200 and response.geturl() == report, "report response")
        raw = response.read(q.MAX_PAGE + 1)
    require(0 < len(raw) <= q.MAX_PAGE, "report bound")
    url = resolve(key, raw.decode("utf-8", errors="strict"))
    h = hashlib.sha256()
    size = 0
    with request(key, url, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") as response, path.open("xb") as f:
        require(response.status == 200 and response.geturl() == url, "workbook response")
        while chunk := response.read(1024 * 1024):
            size += len(chunk)
            require(size <= limit, "workbook byte bound")
            h.update(chunk)
            f.write(chunk)
        meta = {"url": url, "report_url": report, "report_sha256": hashlib.sha256(raw).hexdigest(),
                "bytes": size, "sha256": h.hexdigest(), "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "etag": response.headers.get("ETag"), "last_modified": response.headers.get("Last-Modified")}
    with zipfile.ZipFile(path) as z:
        items = z.infolist()
        names = [i.filename for i in items]
        require(len(items) <= 2000 and len(names) == len(set(names))
                and sum(i.file_size for i in items) <= expanded and "xl/workbook.xml" in names,
                "workbook inventory")
        require(all(not n.startswith("/") and ".." not in n.split("/") and "\\" not in n for n in names)
                and all(not i.flag_bits & 1 for i in items), "safe ZIP members")
        require(not any("vbaproject" in n.lower() or n.lower().startswith("xl/externallinks/") for n in names),
                "active or external workbook content")
    return meta


def qualify(key, path, consume=None):
    sid, _, _, _, _, _, _, _, _, _, max_rows = SPECS[key]
    expected_header = HEADERS[key]
    classifier = provider.classify if key == "xray" else q.classify
    book = openpyxl.load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        require(len(book.worksheets) == 1, "sheet count")
        sheet = book.worksheets[0]
        sheet.reset_dimensions()
        stream = iter(sheet.iter_rows(values_only=True))
        header = tuple(next(stream, ()))
        require(header == expected_header, "exact historical header")
        mapping = q.map_header(header)
        states = Counter()
        kinds = Counter()
        enriched = Counter()
        unknown = Counter()
        statuses = {k: Counter() for k in ("reported_state", "survey_type", "tag_type")}
        literals = {k: Counter() for k in ("survey_type", "tag_type")}
        presence = {k: Counter() for k in FIELDS}
        providers, events, contexts = set(), set(), set()
        days = []
        project_digest, reduced_digest = hashlib.sha256(), hashlib.sha256()
        n = blank = 0
        for ordinal, row in enumerate(stream, 2):
            require(ordinal <= max_rows + 1 and len(row) <= len(expected_header), "row or column bound")
            if not any(v is not None and v != "" for v in row):
                blank += 1
                continue
            row = tuple(row) + (None,) * (len(expected_header) - len(row))
            ccn, event, day, kind = classifier(row, mapping, key)
            st, ss = state(row[4])
            typ, ts = category(row[9], SURVEYS)
            tag_type, tts = category(row[12], TAG_TYPES)
            tag = None if row[10] is None or row[10] == "" else str(row[10]).strip().upper()
            require(tag is None or re.fullmatch(r"[A-Z][0-9]{4}", tag), "exact tag shape")
            ek = enriched_kind(tag, tag_type, tts)
            for field, v, status in (("reported_state", st, ss), ("survey_type", typ, ts), ("tag_type", tag_type, tts)):
                statuses[field][status] += 1
                if status == "unqualified_literal":
                    unknown[field] += 1
                if field in literals and v is not None:
                    literals[field][v] += 1
            if st is not None:
                states[st] += 1
                contexts.add((ccn, st))
            providers.add(ccn)
            events.add((ccn, event, day))
            days.append(day)
            kinds[kind] += 1
            enriched[ek] += 1
            factual = [ordinal, ccn, event, day, st, ss, typ, ts, tag, tag_type, tts, kind, ek]
            require(len(factual) == len(FIELDS), "field inventory")
            for field, value in zip(FIELDS, factual):
                presence[field]["null" if value is None else "retained"] += 1
            project_digest.update(encoded(factual) + b"\n")
            reduced_digest.update(encoded([ordinal, ccn, event, day, kind]) + b"\n")
            if consume is not None:
                consume(tuple(factual))
            n += 1
        require(n > 0 and all(sum(x.values()) == n for x in [kinds, enriched, *statuses.values(), *presence.values()]),
                "full source field populations")
        return {"status": "FIELD_RECOVERY_QUALIFIED", "source_id": sid, "header": list(header),
                "source_observations": n, "blank_rows": blank, "distinct_provider_keys": len(providers),
                "distinct_reported_ccn_state_contexts": len(contexts), "source_scoped_event_keys": len(events),
                "survey_date_min": min(days), "survey_date_max": max(days),
                "row_kinds": dict(kinds), "enriched_row_kinds": dict(enriched),
                "reported_state_counts": dict(states), "field_status": {k: dict(v) for k, v in statuses.items()},
                "recognized_literals": {k: dict(v) for k, v in literals.items()},
                "unqualified_literal_counts": dict(unknown),
                "field_presence": {k: dict(v) for k, v in presence.items()},
                "projected_fields": list(FIELDS), "projected_rows_sha256": project_digest.hexdigest(),
                "reduced_rows_sha256": reduced_digest.hexdigest(), "source_authority_present": False,
                "correction_fields_present": False, "names_addresses_narratives_retained": 0,
                "retained_row_level_records": 0, "confirmed_provider_links": 0, "confirmed_property_links": 0,
                "azure_writes": 0, "public_promotion": False,
                "scope": "Structured source observations, not distinct inspections or current compliance. No authority inference. Unknown literals held. Names, addresses, descriptions and narratives excluded."}
    finally:
        book.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", choices=sorted(SPECS), required=True)
    parser.add_argument("--audit", type=Path, required=True)
    args = parser.parse_args()
    stage = "prior_pin"
    try:
        pin = prior(args.family)
        require(not args.audit.exists() and not args.audit.resolve().is_relative_to(ROOT), "fresh isolated audit")
        with tempfile.TemporaryDirectory(prefix="qcor-field-recovery-") as td:
            path = Path(td) / "source.xlsx"
            stage = "publisher_transport"
            meta = acquire(args.family, path)
            stage = "field_qualification"
            result = qualify(args.family, path)
        result.update(source=meta, historical_archive=pin, same_historical_workbook=meta["sha256"] == pin["sha256"],
                      publisher_downloads=1, reuse_review="pending")
        with args.audit.open("x") as f:
            json.dump(result, f, sort_keys=True, indent=2)
            f.write("\n")
        print("FACILITYSIGNAL_FOUR_QCOR_FIELD_RECOVERY", json.dumps(result, sort_keys=True), flush=True)
    except Exception as exc:
        import traceback
        locations = [{"function": f.name, "line": f.lineno, "file": Path(f.filename).name}
                     for f in traceback.extract_tb(exc.__traceback__)[-6:]]
        parser.exit(1, "Field recovery stopped; " + json.dumps({"stage": stage, "type": type(exc).__name__, "http_status": getattr(exc, "code", None),
                    "locations": locations}) + "; no source values emitted.\n")


if __name__ == "__main__":
    main()
