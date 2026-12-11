"""Execute real-data browser/CSV checks on the existing isolated SNF staging output.

No source retrieval, Blob writes, public serving, screenshots, trace, or private
artifact upload. Only the aggregate receipt is suitable for retention.
"""
import argparse
import csv
import functools
import hashlib
import http.server
import json
import os
from pathlib import Path
import tempfile
import threading
from urllib.parse import parse_qs, urlencode, urlsplit

SHA = "ce2d72f7e76a7a5d6543deeed4c440816d90d898b4b835a31691c1c851b49016"
RECEIPT = "b05a98bcfe47c88d8823063ec5811f293b244d5f6967b4dd6214851812604e9b"
DIR_SHA = {
    "nursing": "36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce",
    "hospital": "222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a",
}
WIDTHS = (390, 1440)
COORD = "S3-Part2-Line-14-Column-3"
SECTION = "Historical contract personnel expense"
ROOT = Path(__file__).resolve().parents[1]


def require(ok):
    if not ok:
        raise ValueError("qualification assertion")


def load(path, sha):
    require(path.is_file() and not path.is_symlink())
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == sha)
    return json.loads(raw)


def key(row):
    return row["state"], row["ccn"]


def directory(runtime, source):
    pack = load(runtime / "web/public-directory" / (source + ".json"), DIR_SHA[source])
    require(pack["source"] == source and len(pack["records"]) == pack["row_count"])
    result = {key(r): r for r in pack["records"]}
    require(len(result) == pack["row_count"])
    return result


def select_cases(rows, nursing):
    groups = {}
    for row in rows:
        groups.setdefault(key(row), []).append(row)
    eligible = {}
    for k, group in sorted(groups.items()):
        group = sorted(group, key=lambda x: (x["period_begin"], x["period_end"]))
        if k in nursing and all(a["period_end"] < b["period_begin"]
                                for a, b in zip(group, group[1:])):
            eligible[k] = group
    pos = next(k for k, g in eligible.items() if any(r["contract_labor_usd"] is not None for r in g))
    blank = next(k for k, g in eligible.items()
                 if k != pos and any(r["contract_labor_usd"] is None for r in g))
    absent = next(k for k in sorted(nursing) if k not in groups)
    positive_report = next(r for r in eligible[pos] if r["contract_labor_usd"] is not None)
    blank_report = next(r for r in eligible[blank] if r["contract_labor_usd"] is None)
    return eligible, pos, blank, absent, positive_report, blank_report


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def value(row):
    return "" if row["contract_labor_usd"] is None else str(row["contract_labor_usd"])


def check_panel(page, rows):
    panel = page.locator("#snf-financial-evidence")
    require(panel.count() == 1)
    require("not total outsourcing" in panel.inner_text().lower())
    table = panel.locator("#snf-financial-reports tbody tr")
    require(table.count() == len(rows))
    by_id = {r["report_key"]: r for r in rows}
    seen = set()
    for tr in table.all():
        cells = tr.locator("td").all_inner_texts()
        require(len(cells) == 4 and cells[0] in by_id and cells[0] not in seen)
        x = by_id[cells[0]]
        seen.add(cells[0])
        require(cells[1] == x["period_begin"] + " to " + x["period_end"])
        require(cells[2].replace(",", "") == value(x) if value(x) else cells[2] == "Not reported")
        require(cells[3] == ("Reported positive" if value(x) else "Not reported — not zero"))
    require(seen == set(by_id))


def download(page, button, *, public_report=False):
    with page.expect_download(timeout=30000) as info:
        page.get_by_role("button", name=button, exact=True).click()
    try:
        with info.value.path().open(encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            expected = (
                ["report_key", "ccn", "state", "period_begin", "period_end",
                 "contract_labor_usd", "evidence_status", "unit", "source_form",
                 "source_coordinate", "projection_sha256"]
                if button == "Export exact financial evidence CSV" else
                ["directory_source", "directory_edition", "directory_ccn",
                 "directory_state", "published_provider", "evidence_section",
                 "metric", "value", "unit", "evidence_state",
                 "source_edition_or_fiscal_period", "source_dataset_or_form",
                 "source_or_qualified_pack_sha256", "association",
                 "source_reference", "facilitysignal_url"]
            )
            if button == "Download combined evidence CSV":
                expected += ["provider_resolution"] if public_report else ["saved_name", "saved_edition", "provider_resolution"]
            require(reader.fieldnames == expected)
            rows = list(reader)
            require(all(set(row) == set(expected) and
                        all(isinstance(v, str) for v in row.values())
                        for row in rows))
            return rows
    finally:
        info.value.delete()


def check_exact_csv(actual, expected):
    by_id = {r["report_key"]: r for r in expected}
    require(len(actual) == len(by_id) and {r["report_key"] for r in actual} == set(by_id))
    for r in actual:
        x = by_id[r["report_key"]]
        require(all(r[k] == x[k] for k in ("ccn", "state", "period_begin", "period_end")))
        require(r["contract_labor_usd"] == value(x))
        require(r["evidence_status"] == ("reported_positive" if value(x) else "not_reported"))
        require(r["unit"] == "USD" and r["source_form"] == "CMS-2540-10"
                and r["source_coordinate"] == COORD and r["projection_sha256"] == SHA)


def check_brief(actual, expected):
    actual = [r for r in actual if r["evidence_section"] == SECTION]
    by_id = {r["report_key"]: r for r in expected}
    require(len(actual) == len(by_id) and {r["source_reference"] for r in actual} == set(by_id))
    for r in actual:
        x = by_id[r["source_reference"]]
        require(r["directory_source"] == "nursing" and r["directory_ccn"] == x["ccn"]
                and r["directory_state"] == x["state"] and r["unit"] == "USD")
        require(r["value"] == value(x) and r["evidence_state"] == ("reported" if value(x) else "not_reported"))
        require(r["source_edition_or_fiscal_period"] == x["period_begin"] + " to " + x["period_end"])
        require(r["source_or_qualified_pack_sha256"] == SHA and COORD in r["source_dataset_or_form"])


def check_public_combined(page, visit, target, expected):
    requested = []

    def watch(route):
        requested.append(True)
        route.abort()

    private_path = "**/hcris-financial/snf-contract-labor.json"
    page.route(private_path, watch)
    try:
        visit(target, "compare")
        require(parse_qs(urlsplit(page.url).query) == {"utm_source": ["isolation-test"]})
        require(page.get_by_role("heading", name="Combined facility evidence report", exact=True).count() == 1)
        require("No portfolio is needed." in page.locator("#content").inner_text())
        require(SECTION not in page.locator("#content").inner_text() and
                page.locator("#snf-financial-evidence").count() == 0)
        rows = download(page, "Download combined evidence CSV", public_report=True)
        require({(r["directory_source"], r["directory_state"], r["directory_ccn"]) for r in rows} == expected)
        require(all(r["provider_resolution"] == "Exact source record" and
                    r["evidence_section"] != SECTION and
                    COORD not in r["source_dataset_or_form"] and
                    r["source_or_qualified_pack_sha256"] != SHA and
                    "snf-financial-candidate" not in r["facilitysignal_url"] and
                    "hcris-financial/" not in r["facilitysignal_url"]
                    for r in rows))
        require(not requested)
    finally:
        page.unroute(private_path, watch)


def run(runtime, staging, output):
    os.umask(0o077)
    require(all(not x.is_relative_to(ROOT) for x in (runtime, staging, output)))
    require(not output.exists() and not output.is_relative_to(runtime)
            and not staging.is_relative_to(runtime))
    require(not (runtime / "regulatory-delivery.json").exists())
    require(not any(x.is_symlink() for x in runtime.rglob("*")))
    s = json.loads(staging.read_bytes())
    require(s["status"] == "PRIVATE_ACTUAL_RUNTIME_CANDIDATE_STAGED"
            and s["receipt_sha256"] == RECEIPT and s["projection_sha256"] == SHA
            and s["bytes"] == 1804656 and s["reports"] == 13408
            and s["public_serving_allowed"] is False and s["native_accepted"] is False
            and s["azure_writes"] == s["publisher_downloads"] == 0)
    projection = runtime / "web/hcris-financial/snf-contract-labor.json"
    require(projection.stat().st_mode & 0o077 == 0 and projection.stat().st_size == 1804656)
    rows = load(projection, SHA)["records"]
    require(len(rows) == 13408 and len({r["report_key"] for r in rows}) == 13408)
    require(sum(r["contract_labor_usd"] is None for r in rows) == 3405)
    require(sum(type(r["contract_labor_usd"]) is int and r["contract_labor_usd"] > 0 for r in rows) == 10003)
    nursing, hospitals = directory(runtime, "nursing"), directory(runtime, "hospital")
    groups, pos, blank, absent, pos_report, blank_report = select_cases(rows, nursing)
    hospital = ("AZ", "030094")
    require(hospital in hospitals)
    from playwright.sync_api import sync_playwright
    handler = functools.partial(QuietHandler, directory=str(runtime))
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        origin = "http://127.0.0.1:" + str(server.server_port)
        base = origin + "/product/"
        def url(view, k=None, source="nursing", active=True, **fields):
            q = {"source": source, "state": k[0], "ccn": k[1]} if k else {}
            q.update(fields)
            return base + ("?snf-financial-candidate=" + SHA if active else "") + "#" + view + "?" + urlencode(q)

        try:
            with tempfile.TemporaryDirectory(prefix="snf-private-browser-") as tmp, sync_playwright() as pw:
                browser = pw.chromium.launch(downloads_path=tmp)
                try:
                    for width in WIDTHS:
                        context = browser.new_context(viewport={"width": width, "height": 900},
                                                      accept_downloads=True, service_workers="block")
                        try:
                            context.route("**/*", lambda route: route.continue_()
                                          if route.request.url.startswith(origin + "/") else route.abort())
                            page = context.new_page()
                            def ready(view):
                                page.locator("#content[data-ready=" + view + "]").wait_for(timeout=120000)
                                require(page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))

                            def visit(target, view):
                                page.goto("about:blank")
                                page.goto(target, wait_until="domcontentloaded", timeout=90000)
                                ready(view)

                            for k in (pos, blank):
                                visit(url("facility", k), "facility")
                                check_panel(page, groups[k])
                                check_exact_csv(download(page, "Export exact financial evidence CSV"), groups[k])
                                page.get_by_role("button", name="Save to portfolio", exact=True).click()
                            for x in (pos_report, blank_report):
                                k = key(x)
                                visit(url("facility", k), "facility")
                                page.locator("#snf-financial-evidence").get_by_role("link", name=x["report_key"], exact=True).click()
                                ready("historical-report")
                                check_panel(page, [x])
                                check_exact_csv(download(page, "Export exact financial evidence CSV"), [x])
                                page.get_by_role("link", name="Back to historical research", exact=True).click()
                                ready("facility")
                                check_panel(page, groups[k])
                            visit(url("facility", absent), "facility")
                            panel = page.locator("#snf-financial-evidence")
                            require("Missing is not zero." in panel.inner_text() and
                                    panel.get_by_role("button", name="Export exact financial evidence CSV").count() == 0)
                            visit(url("historical-report", pos, report=blank_report["report_key"]), "error")
                            require("Exact historical report not found" in page.locator("#content").inner_text()
                                    and page.locator("#snf-financial-evidence").count() == 0)
                            visit(url("facility", pos, active=False), "facility")
                            require(page.locator("#snf-financial-evidence").count() == 0)
                            for k in (pos, blank):
                                visit(url("facility-brief", k), "facility-brief")
                                check_brief(download(page, "Download evidence brief CSV"), groups[k])
                            records = "|".join("nursing:" + ":".join(k) for k in (pos, blank))
                            visit(url("compare", records=records, briefs="1"), "compare")
                            check_brief(download(page, "Download combined evidence CSV"), groups[pos] + groups[blank])
                            visit(url("facility", hospital, source="hospital"), "facility")
                            page.get_by_role("button", name="Save to portfolio", exact=True).click()
                            records += "|hospital:" + ":".join(hospital)
                            visit(url("compare", records=records, briefs="providers"), "compare")
                            check_brief(download(page, "Download combined evidence CSV"), groups[pos] + groups[blank])
                            public_identities = [("nursing", *pos), ("nursing", *blank), ("hospital", *hospital)]
                            providers = "|".join(":".join((kind, state, ccn, DIR_SHA[kind]))
                                                 for kind, state, ccn in public_identities)
                            shared_url = url("compare", providers=providers).replace(
                                "#compare?", "&utm_source=isolation-test#compare?", 1)
                            check_public_combined(page, visit, shared_url, set(public_identities))
                        finally:
                            context.close()
                finally:
                    browser.close()
        finally:
            server.shutdown()
            t.join()
    result = {"status": "PASS_PRIVATE_SCOPED_BROWSER", "projection_sha256": SHA,
              "staging_receipt_sha256": hashlib.sha256(staging.read_bytes()).hexdigest(),
              "widths": list(WIDTHS), "checks": ["positive", "missing", "no_cohort", "mismatched_report",
              "disabled_without_pin", "exact_historical_period", "exact_return", "individual_brief",
              "combined_nursing_brief", "mixed_brief", "source_csv_parity",
              "public_share_isolated_with_private_preview_pin"],
              "public_serving_allowed": False, "native_accepted": False,
              "azure_writes": 0, "publisher_downloads": 0}
    with output.open("x", encoding="utf-8") as f:
        json.dump(result, f, sort_keys=True)
    print("SNF_PRIVATE_SCOPED_BROWSER_PASS")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runtime", type=Path, required=True)
    p.add_argument("--staging-receipt", type=Path, required=True)
    p.add_argument("--receipt", type=Path, required=True)
    a = p.parse_args()
    try:
        require(not any(x.is_symlink() for x in (a.runtime, a.staging_receipt, a.receipt)))
        run(a.runtime.resolve(), a.staging_receipt.resolve(), a.receipt.resolve())
    except Exception:
        p.exit(1, "Private SNF browser qualification stopped; no private evidence emitted.\n")


if __name__ == "__main__":
    main()

