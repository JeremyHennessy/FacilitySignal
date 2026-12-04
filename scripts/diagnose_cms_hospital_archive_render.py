"""One read-only reproduction of the failed official CMS archive listing render.

No download clicks, no archive retrieval, no alternative host requests, no
retry. Aggregate observations only; no arbitrary response bodies or URLs.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from build_combined import require

ROOT = Path(__file__).resolve().parents[1]
PAGE = "https://data.cms.gov/provider-data/archived-data/hospitals"
DATE = re.compile(r"^0?9\s*/\s*30\s*/\s*2026$")
MAX_REQUESTS = 300
MAX_BYTES = 5 * 1024 * 1024
ARCHIVE_SUFFIX = re.compile(r"\.(?:zip|csv|xlsx?|tar|gz|7z)(?:$|/)", re.I)


def disposition(url, resource_type, method):
    p = urlsplit(url)
    if method not in ("GET", "HEAD"):
        return "blocked_method"
    if p.scheme != "https" or p.netloc != "data.cms.gov":
        return "blocked_other_origin"
    if ARCHIVE_SUFFIX.search(p.path) or resource_type in ("media", "websocket", "eventsource"):
        return "blocked_payload"
    if resource_type not in ("document", "script", "stylesheet", "font", "image", "xhr", "fetch", "other"):
        return "blocked_resource_type"
    return "same_origin_read"


def diagnostic():
    from playwright.sync_api import sync_playwright
    requests, responses, failures = Counter(), Counter(), Counter()
    blocked = Counter()
    page_errors = 0
    console_errors = 0
    count = 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
        context = browser.new_context(accept_downloads=False, service_workers="block")
        def gate(route):
            nonlocal count
            count += 1
            req = route.request
            kind = disposition(req.url, req.resource_type, req.method)
            requests[(req.resource_type, kind)] += 1
            if count > MAX_REQUESTS:
                blocked["request_budget"] += 1
                route.abort()
            elif kind == "same_origin_read":
                route.continue_()
            else:
                blocked[kind] += 1
                route.abort()
        context.route("**/*", gate)
        page = context.new_page()
        def response(res):
            responses[(res.request.resource_type, str(res.status))] += 1
        def fail(req):
            failures[(req.resource_type, disposition(req.url, req.resource_type, req.method))] += 1
        def on_error(err):
            nonlocal page_errors
            page_errors += 1
        def on_console(msg):
            nonlocal console_errors
            if msg.type == "error":
                console_errors += 1
        page.on("response", response)
        page.on("requestfailed", fail)
        page.on("pageerror", on_error)
        page.on("console", on_console)
        res = page.goto(PAGE, wait_until="domcontentloaded", timeout=45000)
        require(res is not None and page.url == PAGE, "exact publisher page")
        status = res.status
        heading = page.get_by_role("heading", name="Hospitals data archives", exact=True)
        try:
            heading.wait_for(state="visible", timeout=45000)
        except Exception as e:
            if type(e).__name__ != "TimeoutError":
                raise
        html = page.content().encode()
        require(len(html) <= MAX_BYTES, "DOM evidence size bound")
        # Exact known publisher labels only. Do not log titles, text, paths,
        # third-party host names, console messages or any arbitrary contents.
        markers = page.evaluate("""() => {
            const t=document.body?.innerText||"";
            return {root_children:document.querySelector("#root")?.childElementCount??null,
                heading_count:document.querySelectorAll("h1,h2,h3,[role=heading]").length,
                script_count:document.querySelectorAll("script[src]").length,
                javascript_shell:t.includes("You need to enable JavaScript to run this app."),
                access_denied_marker:/access denied|request blocked|forbidden/i.test(t),
                hospital_archive_text:t.includes("Hospitals data archives"),
                date_text:/0?9\\s*\\/\\s*30\\s*\\/\\s*2026/.test(t)};
        }""")
        date_labels = page.get_by_text(DATE, exact=True)
        result = {"status": "READ_ONLY_RENDER_DIAGNOSTIC_OBSERVED", "listing": PAGE,
                  "http_status": status, "dom_sha256": hashlib.sha256(html).hexdigest(),
                  "dom_bytes": len(html), "markers": markers,
                  "exact_heading_visible": heading.count() == 1 and heading.is_visible(),
                  "exact_date_label_count": date_labels.count(),
                  "request_counts": {a + ":" + b: v for (a,b),v in sorted(requests.items())},
                  "response_counts": {a + ":" + b: v for (a,b),v in sorted(responses.items())},
                  "request_failure_counts": {a + ":" + b: v for (a,b),v in sorted(failures.items())},
                  "blocked_counts": dict(sorted(blocked.items())), "page_errors": page_errors,
                  "console_errors": console_errors, "request_count": count,
                  "archive_downloads": 0, "download_controls_clicked": 0, "azure_writes": 0,
                  "public_promotion": False, "source_acquisition": False,
                  "scope": "Single unchanged-origin render diagnostic, not an archive availability or crosswalk decision."}
        browser.close()
        return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--audit", type=Path, required=True)
    args = p.parse_args()
    try:
        require(not args.audit.exists() and not args.audit.resolve().is_relative_to(ROOT), "fresh isolated audit")
        out = diagnostic()
        with args.audit.open("x") as f:
            json.dump(out, f, sort_keys=True, indent=2)
            f.write("\n")
        print("FACILITYSIGNAL_ARCHIVE_RENDER_DIAGNOSTIC", json.dumps(out, sort_keys=True), flush=True)
    except Exception as e:
        p.exit(1, "Archive render diagnostic stopped: " + type(e).__name__ + "; no source values emitted.\n")


if __name__ == "__main__":
    main()
