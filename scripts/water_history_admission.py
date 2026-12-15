"""Project exact, separately reviewed water editions during protected Pages preparation."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.water_projection_review import ROOT, check, compare_month, count_reports, CDC_RECEIPT, DEP_RECEIPT

PIN = "fd48ee6abaa80752289e1a17afa3dc0a554ca465ed85f6441e00afd23032dbee"
ORIGIN = "verified-water-history"
DIRECTORY = "web/water-history/"


def rules():
    raw = (ROOT/"research/water_history_projection_20261215.json").read_bytes()
    check(hashlib.sha256(raw).hexdigest() == PIN, "water history field decision")
    return json.loads(raw)


def files():
    policy = rules()
    items = {**policy["FS-184"]["months"], "reports": policy["FS-195"]}
    return [dict(path=DIRECTORY+k+".json", origin=ORIGIN, bytes=v["bytes"], sha256=v["sha256"])
            for k, v in items.items()]


def check_manifest(m, required=False):
    selected = [f for f in m["files"] if f["origin"] == ORIGIN or
                f["path"].startswith((DIRECTORY, "product/water-history/"))]
    if not selected and "water_history" not in m and not required:
        return False
    check(selected == files() and m.get("water_history") == PIN, "water history inventory mismatch")
    return True


def aggregate(c):
    def table(k, l):
        return [[x, n, c[l].get(x, 0)] + ([c["clinical_by_onset"].get(x, 0)] if k == "water_by_onset" else [])
                for x, n in sorted(c[k].items())]
    data = dict(onset=table("water_by_onset", "legionella_by_onset"),
                area=table("area", "legionella_by_area"), classification=sorted(c["etiology_status"].items()))
    raw = (json.dumps(data, sort_keys=True, separators=(",", ":"))+"\n").encode()
    check(hashlib.sha256(raw).hexdigest() == rules()["FS-195"]["sha256"], "unexpected aggregate")
    return raw


def append_projection(out, root, m):
    from scripts import archive_cdc_water_outbreaks as cdc, archive_nyc_distribution_history as dep
    from scripts import azure_verified_extension as ext
    from build_combined import readonly, sha
    env = os.environ
    cdc.archive.run_key(env)
    check(env["GITHUB_WORKFLOW_REF"] ==
          "JeremyHennessy/FacilitySignal/.github/workflows/regulatory-pages-deployment.yml@refs/heads/main"
          and env["GITHUB_EVENT_NAME"] in ("push", "workflow_dispatch") and env["GITHUB_JOB"] == "prepare",
          "trusted preparation only")
    dest = out/DIRECTORY
    check(root.resolve() == ROOT and not out.resolve().is_relative_to(ROOT) and not out.is_symlink()
          and not (out/"web").is_symlink() and not dest.exists() and not dest.is_symlink()
          and not (root/DIRECTORY).exists() and not check_manifest(m), "isolated history output")
    dest.mkdir()
    with TemporaryDirectory() as tmp, closing(dep.Reader(env)) as store:
        base = ext.national_manifest(store)
        city, federal = Path(tmp)/"city", Path(tmp)/"federal"
        city.mkdir()
        federal.mkdir()
        _, _, months = dep.restore(store, city, DEP_RECEIPT)
        check(months == rules()["FS-184"]["months"], "unexpected months")
        with closing(readonly(city/"projection.sqlite3")) as db:
            for month, body in db.execute("SELECT month,body FROM private_months ORDER BY month"):
                pages = db.execute("SELECT body FROM pages WHERE month=? ORDER BY offset_rows", (month,))
                compare_month(month, body, pages, months[month])
                (dest/(month+".json")).write_bytes(body)
        rec, _, records = cdc.restore(store, federal, cdc.identity_hash(), CDC_RECEIPT)
        counts = count_reports(records)
        check(all(rec["summary"][k] == v for k, v in counts.items()), "CDC count parity")
        (dest/"reports.json").write_bytes(aggregate(counts))
        ext.unchanged(store, base)
        store.private()
    for entry in files():
        path = out/entry["path"]
        check(path.stat().st_size == entry["bytes"] and sha(path) == entry["sha256"], "water history output")
        m["files"].append(entry)
        m["runtime_files"] += 1
        m["runtime_bytes"] += entry["bytes"]
    m["water_history"] = PIN
    check_manifest(m, required=True)
