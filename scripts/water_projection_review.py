"""Read the two sealed water archives. Only aggregate review evidence leaves the runner."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from scripts.water_history_tables import check, ROOT

DEP_RECEIPT = "45b22a6635d261186f52dec4565155ff5fc9ae946c21f21457573b1c180f2ba6"
CDC_RECEIPT = "3c50d9df88fbe43b02bbb540715657157ef12f4ba004ce7f595f65882f0d9c5c"
FIELDS = ["source_row", "sampledatetime", "borough", "sample_type", "analyte",
          "final", "units", "resultstatus"]
CARE = {"Hospital", "Assisted Living/Rehab", "Long-term care/nursing home/assisted living facility"}


def compare_month(month, body, pages, expected):
    check(body and len(body) == expected["bytes"] and sha256(body).hexdigest() == expected["sha256"]
          and expected["held"] is False, "unreviewed projection")
    doc = json.loads(body)
    rows = doc.pop("rows")
    check(doc == dict(version=1, dataset="bkwf-xfky", source="FS-184", month=month,
                      columns=["row", *FIELDS[1:]]), "projection schema")
    original = ([item.get(field) for field in FIELDS] for page, in pages for item in json.loads(page))
    check(len(rows) == expected["rows"] and all(a == b for a, b in zip(original, rows, strict=True)),
          "publisher field or order mismatch")
    return len(rows)


def count_reports(records):
    counts = {key: Counter() for key in ("water_by_onset", "area", "legionella_by_onset",
              "legionella_by_area", "etiology_status", "clinical_settings", "clinical_by_onset")}
    for _, year, mode, agents, statuses, venues, _, _, area in records:
        check(mode == "Water", "unexpected transmission mode")
        area = area or "Unreported"
        counts["water_by_onset"][year] += 1
        counts["area"][area] += 1
        names = (agents or "").split(";")
        status = (statuses or "").lower().split(";")
        hits = [i for i, name in enumerate(names) if re.match(r"^legionella\b", name.strip(), re.I)]
        if not hits:
            continue
        selected = {status[i].strip() for i in hits} if len(status) == len(names) else set()
        label = {frozenset(["confirmed"]): "confirmed", frozenset(["suspected"]): "suspected"}.get(
            frozenset(selected), "unresolved")
        counts["etiology_status"][label] += 1
        counts["legionella_by_onset"][year] += 1
        counts["legionella_by_area"][area] += 1
        care = CARE.intersection(v.strip() for v in (venues or "").split(";"))
        if care:
            counts["clinical_settings"].update(care)
            counts["clinical_by_onset"][year] += 1
    return {key: dict(value) for key, value in counts.items()}


def review(env):
    from build_combined import readonly
    from scripts import archive_nyc_distribution_history as dep, archive_cdc_water_outbreaks as cdc
    from scripts import azure_verified_extension as ext

    check(env["GITHUB_WORKFLOW_REF"] ==
          "JeremyHennessy/FacilitySignal/.github/workflows/water-projection-review.yml@refs/heads/main"
          and env["GITHUB_EVENT_NAME"] == "push" and env["GITHUB_RUN_ATTEMPT"] == "1"
          and env["GITHUB_JOB"] == "review", "trusted review only")
    os.umask(0o077)
    root = Path(env["RUNNER_TEMP"]).resolve()
    check(not root.is_relative_to(ROOT), "temporary storage only")
    with closing(dep.Reader(env)) as store, TemporaryDirectory(dir=root) as tmp:
        national = ext.national_manifest(store)
        city, federal = Path(tmp)/"city", Path(tmp)/"federal"
        city.mkdir()
        federal.mkdir()
        pin, summary, months = dep.restore(store, city, DEP_RECEIPT)
        check(pin == DEP_RECEIPT and summary["facility_links"] == 0, "city scope")
        with closing(readonly(city/"projection.sqlite3")) as db:
            for month, body in db.execute("SELECT month,body FROM private_months ORDER BY month"):
                pages = db.execute("SELECT body FROM pages WHERE month=? ORDER BY offset_rows", (month,))
                compare_month(month, body, pages, months[month])
        rec, receipt, records = cdc.restore(store, federal, cdc.identity_hash(), CDC_RECEIPT)
        counts = count_reports(records)
        totals = [sum(counts[k].values()) for k in ("water_by_onset", "legionella_by_onset", "clinical_by_onset")]
        check(receipt == CDC_RECEIPT and totals == [3106, 937, 374] and
              all(rec["summary"][k] == v for k, v in counts.items()), "CDC independent counts")
        ext.unchanged(store, national)
        store.private()
    proof = dict(commit=env["GITHUB_SHA"], public_promotion=False, city_receipt=pin,
                 federal_receipt=receipt, monthly=months, compared_fields=FIELDS, counts=counts)
    with (root/"water-review-counts.json").open("x") as f:
        json.dump(proof, f, indent=2, sort_keys=True)


if __name__ == "__main__":
    review(os.environ)
