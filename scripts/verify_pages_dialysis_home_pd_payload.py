"""Opt-in real payload QA against a separately staged local candidate.

No source calls, mutations, screenshots, IDs, names, per-provider output or
browser Internet access. Require the independently reviewed payload SHA-256.
"""
import argparse
from collections import Counter
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from threading import Thread
from urllib.parse import urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

PAYLOAD = "web/dialysis-home-pd-evidence.json"
HOME = "sp_home_trng_sprt_pd_sw"
CSS = f'[data-field="{HOME}"]'
PIN = re.compile(r'^const dialysisHomePdPin="([0-9a-f]{64})";$', re.MULTILINE)
LABELS = {"reported_yes": "Reported yes", "reported_no": "Reported no", "not_available": "Not available"}
EXPECTED = {"reported_yes": 981, "reported_no": 1197, "not_available": 16}
DIR_PIN = "e8343f678ec1780ac49047f162754657f60eaa3f61b1d4f48ea4b55d39d4008a"
BASE_PIN = "9617a05946fc165416c1c69c937eaeb4d82f29871bd7f04a88413664c80cb738"
SOURCE_PIN = "50b3fd74d88e08d2eaaf60e11a9230175acae0045b9fe9f803b91be8b8359dd2"
DICT_PIN = "bd68d76dc72ee5c3b3249c459644ff2ed90c8e8cf6e182b76742ec53164c0594"
NO_FALLBACK = "Home peritoneal dialysis evidence could not be loaded; no service status inferred."
BASE_ROUTE = "http://127.0.0.1:"


def require(ok):
    if not ok:
        raise ValueError("QA invariant failed")


def pairs(p):
    result = dict(p)
    require(len(result) == len(p))
    return result


def validate(root, pin):
    js = (root/"web/pages.js").read_bytes()
    script = js.decode("utf8")
    require(PIN.findall(script) == [pin] and script.count("const dialysisHomePdPin=") == 1)
    script_sha = sha256(js).hexdigest()
    require(('src="web/pages.js?v='+script_sha[:16]+'"') in (root/"index.html").read_text())
    raw = (root/PAYLOAD).read_bytes()
    require(0 < len(raw) < 100_000 and sha256(raw).hexdigest() == pin)
    data = json.loads(raw, object_pairs_hook=pairs)
    directory = (root/"web/public-directory/dialysis.json").read_bytes()
    base = (root/"web/dialysis-service-evidence.json").read_bytes()
    require(sha256(directory).hexdigest() == DIR_PIN and sha256(base).hexdigest() == BASE_PIN)
    expected = {"format_version": 1, "api_version": "8b2c0a70-7e47-4b0f-a592-e51eb315cead", "registry": "iqies",
                "period": "2026-07-01/2026-09-30", "field": HOME, "source_sha256": SOURCE_PIN,
                "dictionary_sha256": DICT_PIN, "public_dialysis_sha256": DIR_PIN, "approved_evidence_sha256": BASE_PIN}
    records = data.pop("records")
    require(type(data["format_version"]) is int and data == expected and type(records) is dict
            and len(records) == 2194 and all(type(v) is str and v in LABELS for v in records.values())
            and Counter(records.values()) == EXPECTED)
    base_records = json.loads(base)["records"]
    directory_items = json.loads(directory)["records"]
    directory_by_id = {r["ccn"]: r for r in directory_items}
    require(len(directory_by_id) == len(directory_items) == 7471 and set(records) == set(base_records)
            and set(records) <= set(directory_by_id))
    require(raw == (json.dumps({**data, "records": records}, sort_keys=True, separators=(",", ":"))+"\n").encode("ascii"))
    samples = {token: directory_by_id[next(i for i in sorted(records) if records[i] == token)] for token in LABELS}
    unlinked = next(row for row in directory_items if row["ccn"] not in records)
    return samples, unlinked, script_sha[:16]


class LoopbackHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def profile(page, base, row, state=None, section="services"):
    page.goto(base+"#detail?"+urlencode({"source": "dialysis", "id": row["ccn"], "state": state or row["state"], "section": section}))


def browser_qa(root, sha, samples, unlinked, script_suffix):
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(LoopbackHandler, directory=str(root))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"{BASE_ROUTE}{server.server_port}/"
        expected_path = "/"+PAYLOAD
        expected_query = "v="+sha[:16]
        with sync_playwright() as w:
            b = w.chromium.launch(headless=True, args=["--no-sandbox"])
            for width in (390, 768, 1024, 1440):
                page = b.new_page(viewport={"width": width, "height": 900}, service_workers="block")
                counts = Counter()
                deny_sidecar = False
                def guard(route):
                    parts = urlsplit(route.request.url)
                    local = parts.scheme == "http" and parts.hostname == "127.0.0.1" and parts.port == server.server_port
                    if not local:
                        counts["unexpected_external"] += 1
                        route.abort()
                    elif parts.path == expected_path:
                        require(parts.query == expected_query)
                        counts["sidecar"] += 1
                        if deny_sidecar:
                            route.fulfill(status=404)
                        else:
                            route.continue_()
                    else:
                        if parts.path == "/web/pages.js" and parts.query == "v="+script_suffix:
                            counts["script"] += 1
                        route.continue_()
                page.route("**/*", guard)
                page.on("pageerror", lambda _: counts.update(["page_error"]))
                for index, (token, row) in enumerate(samples.items()):
                    with page.expect_response(lambda r: r.url == base+PAYLOAD+"?"+expected_query) as received:
                        profile(page, base, row, section="summary" if index == 1 else "services")
                    expect(page.locator(".dialysis-profile")).to_have_attribute("data-home-pd", "ready")
                    expect(page.locator(CSS+" dd")).to_have_text(LABELS[token])
                    require(received.value.status == 200 and sha256(received.value.body()).hexdigest() == sha)
                require(counts["script"] >= 1 and counts["sidecar"] == 3)
                profile(page, base, unlinked)
                expect(page.locator(".dialysis-profile")).to_have_attribute("data-evidence", "unlinked")
                expect(page.locator(CSS)).to_have_count(0)
                yes = samples["reported_yes"]
                profile(page, base, yes, state="AK" if yes["state"] != "AK" else "NY")
                expect(page.get_by_text("No matching source record returned.")).to_be_visible()
                expect(page.locator(CSS)).to_have_count(0)
                require(counts["sidecar"] == 3)
                deny_sidecar = True
                profile(page, base, yes)
                expect(page.locator(".dialysis-profile[data-evidence=corroborated]")).to_have_attribute("data-home-pd", "unavailable")
                expect(page.get_by_text(NO_FALLBACK, exact=True)).to_be_visible()
                expect(page.locator(CSS)).to_have_count(0)
                require(counts["sidecar"] == 4 and not counts["unexpected_external"] and not counts["page_error"])
                page.close()
            b.close()
        server.shutdown()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path, help="Separately staged local Pages candidate")
    p.add_argument("--expected-sha256", required=True, help="Independently reviewed payload digest")
    opts = p.parse_args()
    stage = "pins and canonical payload"
    try:
        require(re.fullmatch("[0-9a-f]{64}", opts.expected_sha256) is not None)
        directory = opts.root.resolve()
        inputs = validate(directory, opts.expected_sha256)
        stage = "offline browser profile and fallback checks"
        browser_qa(directory, opts.expected_sha256, *inputs)
    except Exception:
        # Playwright exceptions can include profile URL fragments. Report only the failing stage.
        raise SystemExit(f"DIALYSIS_HOME_PD_REAL_PAYLOAD_QA_STOP: {stage}") from None
    print("DIALYSIS_HOME_PD_REAL_PAYLOAD_QA_PASS widths=390,768,1024,1440 states=981,1197,16")


if __name__ == "__main__":
    main()
