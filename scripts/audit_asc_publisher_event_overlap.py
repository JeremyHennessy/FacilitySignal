"""Compare pinned alternative ASC workbooks to reduced FS-025 by exact typed key.

Aggregate only. Exclude malformed identifiers, blank and ambiguous dates, and
all names, text, addresses, survey notes and plans. Never link on date alone.
"""
from collections import Counter
from datetime import date, datetime
import hashlib
import io
import json
import re
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import build_opener
from zipfile import ZipFile

import openpyxl
from scripts import audit_asc_publisher_archives as source
from scripts import audit_qcor_public_private_boundaries as public
from scripts.audit_qcor_public_private_boundaries import require

PINS = {
    "complaint": (1398010, "75a0ede6f4ea99f125fc4f09bdf438cdc27641c9599bde985e2c6ac19ff41167",
                  1, "0a70d3efaf0b6dd5e1c750a0ca2f9d3b07f307673f18b0b785c001d521d6c8fe"),
    "survey_2023q2": (83341434, "851c563752e3a2a416e453a2ed016a224197a29db07149229b4e017f007c25c7",
                      3, "6af839abc1b1d7f862bbbe474304812b958349eb424a7cb7dbf1a4f4c0b7f328"),
}
SAFE = source.KNOWN | {"facilityname", "providername", "streetaddress", "facilityaddress",
                       "address", "city", "zipcode", "zip", "cmsregion", "region", "standard",
                       "inspectiontype", "deficiency", "text", "deficiencydescriptiontext",
                       "statementofdeficiency", "complaintid", "complaintnumber", "complainttype",
                       "deficiencynarrative", "deficiencycategory", "tagtext", "deficiencysummary",
                       "deficiencyprefix", "tagprefix", "statementofdeficienciestext", "cfr",
                       "deficiencytagdescription", "providerid", "deficiencytypetext", "prefix"}


def event_key(provider, event, value):
    if not isinstance(provider, str) or not re.fullmatch("[0-9]{2}C[0-9]{7}", provider):
        raise ValueError("provider")
    if not isinstance(event, str) or not re.fullmatch("[A-Z0-9]+(?:-[A-Z0-9]+)*", event) or len(event) > 32:
        raise ValueError("event")
    try:
        if isinstance(value, datetime):
            require(value.time() == datetime.min.time(), "timestamp")
            value = value.date()
        elif isinstance(value, str):
            if re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
                value = date.fromisoformat(value)
            elif re.fullmatch("[0-9]{1,2}/[0-9]{1,2}/[0-9]{4}", value):
                value = datetime.strptime(value, "%m/%d/%Y").date()
        require(type(value) is date, "calendar")
    except ValueError:
        raise ValueError("date") from None
    return provider, event, value.isoformat()


def compare(rows, baseline):
    keys, excluded = Counter(), Counter()
    for count, (provider, event, day) in enumerate(rows, 1):
        require(count <= 500000, "row ceiling")
        try:
            key = event_key(provider, event, day)
        except ValueError as exc:
            require(str(exc) in ("provider", "event", "date"), "unknown failure")
            excluded[str(exc)] += 1
            continue
        keys[key] += 1
    common = keys.keys() & baseline.keys()
    days = [k[2] for k in keys]
    return dict(rows=sum(keys.values()) + sum(excluded.values()), excluded_first_reason=dict(excluded),
                qualified_key_rows=sum(keys.values()), distinct_tuples=len(keys),
                distinct_provider_literals=len({k[0] for k in keys}),
                first_date=min(days, default=None), last_date=max(days, default=None),
                matching_tuples=len(common), equal_row_multiplicity=sum(keys[k] == baseline[k] for k in common),
                unmatched_tuples=len(keys)-len(common), baseline_only_tuples=len(baseline)-len(common))


def workbook_keys(z, n, header_sha, schemas):
    budget = [source.LIMIT]
    members = source.bounded(z, budget, 80)
    require(len(members) == n, "member count")
    for item in members:
        require(item.file_size <= source.CAP and item.filename.lower().endswith(".xlsx"), "workbook")
        stream = io.BytesIO(z.read(item))
        with ZipFile(stream) as inner:
            source.bounded(inner, budget, 1000)
        stream.seek(0)
        wb = openpyxl.load_workbook(stream, read_only=True, data_only=True, keep_links=False)
        try:
            require(len(wb.worksheets) == 1, "single sheet")
            ws = wb.worksheets[0]
            ws.reset_dimensions()
            rows = ws.iter_rows(values_only=True)
            header = next(rows)
            require(source.headers([header])["header_sha256"] == header_sha, "header changed")
            names = [re.sub("[^a-z0-9]", "", str(x).casefold()) for x in header]
            schemas.append([k if k in SAFE else "unreviewed" for k in names])
            selected = ["facilityid", "eventid", "inspectiondate"]
            require(all(names.count(k) == 1 for k in selected), "event columns")
            indexes = [names.index(k) for k in selected]
            for row in rows:
                yield tuple(row[i] if i < len(row) else None for i in indexes)
        finally:
            wb.close()


def read_public():
    base = public.ROOT / "web/cms-qcor-extension"
    manifest = public.pinned(base / "manifest.json", {"sha256": public.MANIFEST})
    keys = Counter()
    for name, pin in manifest["shards"].items():
        if not name.startswith("FS-025-"):
            continue
        shard = public.pinned(base / "shards" / (name + ".json"), pin)
        for provider, records in shard["records"].items():
            for _, event, day, _ in records["rows"]:
                keys[event_key(provider, event, day)] += 1
    require(len(keys) == 13755 and sum(keys.values()) == 61443, "public cohort")
    return keys


def audit_one(kind, baseline):
    size, sha, n, header = PINS[kind]
    url = source.TARGETS[kind]
    result = dict(expected_sha256=sha, authority_verified=False, rows_admitted=0)
    try:
        with build_opener(source.NoRedirect()).open(url, timeout=90) as response, tempfile.TemporaryFile() as f:
            require(response.status == 200 and response.url == url, "response")
            h = hashlib.sha256()
            while block := response.read(1024 * 1024):
                require(f.tell() + len(block) <= size, "size cap")
                h.update(block)
                f.write(block)
            require(f.tell() == size and h.hexdigest() == sha, "archive hash")
            f.seek(0)
            with ZipFile(f) as z:
                schemas = []
                result["comparison"] = compare(workbook_keys(z, n, header, schemas), baseline)
                result.update(stage="PINNED_TUPLE_COMPARISON_ONLY", workbook_headers=schemas)
    except HTTPError as e:
        result.update(stage="HTTP_HOLD", http=e.code)
    except (URLError, OSError):
        result.update(stage="TRANSPORT_HOLD")
    except ValueError:
        result.update(stage="VALIDATION_HOLD")
    return result


if __name__ == "__main__":
    baseline = read_public()
    print(json.dumps(dict(reduced_manifest_sha256=public.MANIFEST,
                          archives={k: audit_one(k, baseline) for k in PINS},
                          public_promotion=False, raw_records_emitted=0, azure_writes=0), sort_keys=True))
