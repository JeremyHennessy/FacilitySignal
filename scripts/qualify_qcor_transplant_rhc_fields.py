"""Bounded omitted-field qualification for the retained transplant and RHC editions.

Read-only publisher access, exact source contract, aggregate receipt only.
Prior reduced populations remain immutable. No source rows or narrative publication.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import tempfile
from urllib.request import Request, build_opener, HTTPRedirectHandler
import zipfile

import openpyxl
from build_combined import require
from scripts import qualify_qcor_expansion as q
from scripts.qualify_qcor_asc_fields import category, state, encoded, SURVEY_TYPES, TAG_TYPES, FIELDS

ROOT = Path(__file__).resolve().parents[1]
HEADER = ("CCN", "Facility Name", "Street Address", "City", "State/Territory", "ZIP",
          "CMS Region", "Survey Event ID", "Survey Date", "Survey Type", "Deficiency Tag",
          "Deficiency Description", "Deficiency Tag Type", "Statement of Deficiency Text (Part 1)",
          "Statement of Deficiency Text (Part 2)")
# Each exact historical report/endpoint and source namespace is independently pinned.
SPECS = {
    "transplant": ("FS-024", "Transplant_2567_Reports", "downloadTransplant2567",
                   "fd21478cc1952c97846dbb131c71d19385cbbff8d5f8ea2bafb3570674737a43",
                   6634, 263, 1033, 45827150713, 20_000_000, 200_000_000, 30_000),
    "rhc": ("FS-026", "RHC_2567_Reports", "downloadRHC2567",
            "6bc5ea259da6149770068d823f8223704e05e6505032d7b0528aa98bc3a66fc1",
            16481, 3284, 4246, 45827861053, 30_000_000, 300_000_000, 60_000),
}
# Explicitly recognized literals only; no inferred survey authority or tag semantics.
SURVEYS = SURVEY_TYPES | {"recertification", "initial certification", "sample validation",
                          "focused infection control", "other-fed", "reaccreditation",
                          "full accreditation"}
BASE = "https://qcor.cms.gov/"


def prior(key, root=ROOT):
    sid, page, endpoint, digest, rows, providers, events, run, *_ = SPECS[key]
    lock = json.loads((root / "research/expanded_source_lock_20261126.json").read_text())
    rec = json.loads((root / "research/azure_extension_recovery_pin_20261126.json").read_text())["source_log_results"][sid]
    cov = json.loads((root / "research/coverage_status.json").read_text())["qcor_expansion_qualified_baselines"][key]
    entries = [p for p in lock["expanded_sources"] if p["source_id"] == sid]
    require(len(entries) == 1, "prior source membership")
    p = entries[0]
    a = cov["audit"]
    require(p["sha256"] == rec["source_sha256"] == a["source"]["sha256"] == digest
            and p["qualified_rows"] == rec["rows"] == a["stored_rows"] == rows
            and rec["distinct_source_provider_keys"] == a["distinct_provider_keys"] == providers
            and rec["source_event_keys"] == a["distinct_survey_event_keys"] == events
            and rec["original_qualification_run"] == cov["run"] == run
            and p["url"] == a["source"]["url"] == BASE + endpoint
            and a["header"] == list(HEADER)
            and q.report_spec(key)[:2] == (sid, page), "exact historical reduced source pin")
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
    url = q.resolve_download(html, key)
    require(url == BASE + endpoint, "exact historical workbook endpoint")
    return url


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


def enriched_kind(tag, tag_type, status):
    if tag is None and status == "missing":
        return "no_tag_reported"
    if status != "recognized_literal" or not tag:
        return "unresolved_tag_kind"
    typ = tag_type.strip().casefold()
    if typ == "memo" and tag.endswith("0000"):
        return "memo"
    if typ == "memo" or tag.endswith("0000"):
        return "unresolved_tag_kind"
    return "nonmemo_tag" if typ in {"standard", "condition", "requirement", "element"} else "unresolved_tag_kind"


def qualify(key, path, consume=None):
    sid, _, _, _, _, _, _, _, _, _, max_rows = SPECS[key]
    book = openpyxl.load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        require(len(book.worksheets) == 1, "sheet count")
        sheet = book.worksheets[0]
        sheet.reset_dimensions()
        stream = iter(sheet.iter_rows(values_only=True))
        header = tuple(next(stream, ()))
        require(header == HEADER, "exact historical header")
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
            require(ordinal <= max_rows + 1 and len(row) <= len(HEADER), "row or column bound")
            if not any(v is not None and v != "" for v in row):
                blank += 1
                continue
            row = tuple(row) + (None,) * (len(HEADER) - len(row))
            ccn, event, day, kind = q.classify(row, mapping, key)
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
        print("FACILITYSIGNAL_REMAINING_QCOR_FIELD_RECOVERY", json.dumps(result, sort_keys=True), flush=True)
    except Exception as exc:
        import traceback
        locations = [{"function": f.name, "line": f.lineno, "file": Path(f.filename).name}
                     for f in traceback.extract_tb(exc.__traceback__)[-6:]]
        parser.exit(1, "Field recovery stopped; " + json.dumps({"stage": stage, "type": type(exc).__name__,
                    "locations": locations}) + "; no source values emitted.\n")


if __name__ == "__main__":
    main()
