"""Verify the individually observed Medicare home health destinations."""
import argparse
import json
import os
from functools import partial
from hashlib import sha256
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from test_pages_hospital_historical_report import ASSETS, ROOT, WIDTHS, Quiet, assert_response, profile

PUBLIC = "https://jeremyhennessy.github.io/FacilitySignal/"
MEDICARE = "https://www.medicare.gov/care-compare/details/home-health/017143/view-all?state=AL"
DIRECTORY = "web/public-directory/home-health.json"
PROJECTION = "3b244338ff11e39258aa0620a4b3a6f1813c6b8569f0290380f06493e0344d3d"
PANEL = ".hha-care-compare"
TARGET = {"source": "home-health", "id": "017143", "state": "AL"}
MONTGOMERY = {"source": "home-health", "id": "017000", "state": "AL"}
MONTGOMERY_URL = "https://www.medicare.gov/care-compare/details/home-health/017000/view-all"
TEXAS = {
    "457383": ("ABILENE", "79602", "749 GATEWAY STREET SUITE 101",
               "https://www.medicare.gov/care-compare/details/home-health/457383/view-all?state=TX"),
    "457548": ("LUBBOCK", "79423", "8806 UNIVERSITY AVENUE",
               "https://www.medicare.gov/care-compare/details/home-health/457548/view-all"),
}
OUT = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "hha-medicare-handoff"


def run(base, local):
    raw = (ROOT / DIRECTORY).read_bytes()
    assert sha256(raw).hexdigest() == PROJECTION
    directory = json.loads(raw)
    agency, = (r for r in directory["records"] if r["ccn"] == TARGET["id"])
    assert {k: agency[k] for k in ("name", "state", "city", "address", "zip")} == {
        "name": "D W MCMILLAN HOME HEALTH", "state": "AL", "city": "BREWTON", "address": "114 W JACKSON STREET", "zip": "36426",
    }
    montgomery, = (r for r in directory["records"] if r["ccn"] == MONTGOMERY["id"])
    authority = "ALABAMA DEPARTMENT OF PUBLIC HEALTH HOME CARE"
    assert tuple(montgomery[k] for k in ("state", "name", "city", "zip", "address")) == (
        "AL", authority, "MONTGOMERY", "36104", "201 MONROE STREET, THE RSA TOWER, SUITE 1180")
    peer = next(r for r in directory["records"] if r["state"] == "AL" and r["ccn"] not in (TARGET["id"],MONTGOMERY["id"]))
    brand = "CAPROCK HOME HEALTH SERVICES INC"
    for ccn, (city, zipcode, address, _) in TEXAS.items():
        row, = (r for r in directory["records"] if r["ccn"] == ccn)
        assert (row["state"], row["name"], row["city"], row["zip"], row["address"]) == ("TX", brand, city, zipcode, address)
    same_name = next(r for r in directory["records"] if r["ccn"] == "458001")
    assert same_name["name"] == brand and (same_name["state"], same_name["city"]) == ("TX", "SAN ANTONIO")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
        for width in WIDTHS:
            page = browser.new_page(viewport={"width": width, "height": 900}, service_workers="block")
            responses, requests, errors = [], [], []
            page.on("response", lambda r: responses.append(r))
            page.on("request", lambda r: requests.append(r.url))
            page.on("pageerror", lambda e: errors.append(str(e)))
            entry = base + ("?utm_source=chatgpt.com" if width in (390, 1024) else "")
            page.goto(entry + profile(TARGET))
            expect(page.get_by_role("heading", name=agency["name"], exact=True)).to_be_visible()
            expect(page.locator(PANEL)).to_have_count(0)
            for path,digest in ASSETS.items():
                assert_response(responses, entry if path == "index.html" else base + path + "?v=" + digest[:16], digest)
            page.get_by_role("link", name="Sources & coverage", exact=True).click()
            panel = page.locator(PANEL)
            expect(panel).to_have_attribute("data-evidence", "source-link")
            expect(panel.get_by_role("heading", name="Home health quality on Medicare.gov", exact=True)).to_be_visible()
            link = panel.get_by_role("link", name="Medicare.gov quality details", exact=True)
            expect(link).to_have_attribute("href", MEDICARE)
            expect(link).to_have_attribute("target", "_blank")
            expect(link).to_have_attribute("rel", "noopener noreferrer")
            expect(link).to_have_attribute("referrerpolicy", "no-referrer")
            assert_response(responses, base + DIRECTORY, PROJECTION)
            detail = panel.inner_text()
            assert "different release" in detail and "does not verify current services, compliance, service area, or individual care locations." in detail
            assert not any(c.isdigit() for c in detail), "Publisher measurements must not be copied into this card"
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            panel.screenshot(path=str(OUT / f"{width}-hha-medicare-panel.png"))
            page.screenshot(path=str(OUT / f"{width}-hha-medicare-full.png"), full_page=True)
            page.reload()
            expect(link).to_have_attribute("href", MEDICARE)
            page.go_back()
            expect(page.get_by_role("heading", name="Provider identity", exact=True)).to_be_visible()
            expect(panel).to_have_count(0)
            page.go_forward()
            expect(link).to_have_attribute("href", MEDICARE)

            page.goto(entry + profile(MONTGOMERY))
            expect(page.get_by_role("heading",name=authority,exact=True)).to_be_visible()
            expect(panel).to_have_count(0)
            page.get_by_role("link",name="Sources & coverage",exact=True).click()
            expect(panel).to_have_count(1)
            expect(panel).to_have_attribute("data-evidence","source-link")
            expect(link).to_have_attribute("href",MONTGOMERY_URL)
            expect(link).to_have_attribute("referrerpolicy","no-referrer")
            expect(page.get_by_role("cell",name="017000",exact=True)).to_be_visible()
            assert "individual care locations" in panel.inner_text() and not any(c.isdigit() for c in panel.inner_text())
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            page.reload()
            expect(link).to_have_attribute("href",MONTGOMERY_URL)
            panel.screenshot(path=str(OUT / f"{width}-montgomery-hha-medicare-panel.png"))
            page.screenshot(path=str(OUT / f"{width}-montgomery-hha-medicare-full.png"),full_page=True)
            page.go_back()
            expect(page.get_by_role("heading",name="Provider identity",exact=True)).to_be_visible()
            expect(panel).to_have_count(0)
            page.go_forward()
            expect(link).to_have_attribute("href",MONTGOMERY_URL)
            page.goto(entry + profile({**MONTGOMERY,"state":"TX","section":"sources"}))
            expect(page.get_by_text("No matching source record returned.",exact=True)).to_be_visible()
            expect(panel).to_have_count(0)

            for ccn, (city, _, _, href) in TEXAS.items():
                page.goto(entry + profile({"source":"home-health","id":ccn,"state":"TX","section":"sources"}))
                expect(page.get_by_role("heading",name=brand,exact=True)).to_be_visible()
                expect(panel).to_have_count(1)
                expect(panel).to_have_attribute("data-evidence","source-link")
                expect(link).to_have_attribute("href",href)
                expect(link).to_have_attribute("referrerpolicy","no-referrer")
                expect(page.get_by_role("cell",name=ccn,exact=True)).to_be_visible()
                assert not any(c.isdigit() for c in panel.inner_text())
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                page.reload()
                expect(link).to_have_attribute("href",href)
                panel.screenshot(path=str(OUT / f"{width}-{city.lower()}-hha-medicare-panel.png"))
                page.screenshot(path=str(OUT / f"{width}-{city.lower()}-hha-medicare-full.png"),full_page=True)
            page.goto(entry + profile({"source":"home-health","id":same_name["ccn"],"state":"TX","section":"sources"}))
            expect(page.get_by_role("heading",name=brand,exact=True)).to_be_visible()
            expect(page.get_by_role("heading",name="Source and release",exact=True)).to_be_visible()
            expect(panel).to_have_count(0)

            page.goto(entry + profile({**TARGET, "state":"NY", "section":"sources"}))
            expect(page.get_by_text("No matching source record returned.",exact=True)).to_be_visible()
            expect(panel).to_have_count(0)
            page.goto(entry + profile({**TARGET, "id":peer["ccn"], "section":"sources"}))
            expect(page.get_by_role("heading", name="Source and release", exact=True)).to_be_visible()
            expect(panel).to_have_count(0)
            if width == 390:
                for ccn in ("017143","017000",*TEXAS):
                    page.goto(entry + profile({"source":"home-health","id":ccn,"section":"sources"}))
                    expect(page.get_by_role("heading",name="Source and release",exact=True)).to_be_visible()
                    expect(panel).to_have_count(0)
                if local:
                    pattern = "**/" + DIRECTORY
                    # Keep the target record and directory envelope intact. A different row changes the pack digest.
                    directory["records"][-1]["name"] += " (mock edition drift)"
                    drift_bytes = json.dumps(directory).encode()
                    page.route(pattern, lambda r:r.fulfill(status=200,content_type="application/json",body=drift_bytes))
                    page.goto(entry + profile({**TARGET,"section":"sources"}))
                    expect(page.get_by_role("heading",name="Source and release",exact=True)).to_be_visible()
                    expect(panel).to_have_count(0)
                    page.unroute(pattern)
                    # A second identity row is never simple first-wins.
                    directory["records"][-1] = agency
                    double_bytes = json.dumps(directory).encode()
                    page.route(pattern, lambda r:r.fulfill(status=200,content_type="application/json",body=double_bytes))
                    page.goto(entry + profile({**TARGET,"section":"sources"}))
                    page.reload()
                    expect(page.get_by_text("Multiple source records share the requested identifier;",exact=False)).to_be_visible()
                    expect(panel).to_have_count(0)
                    page.unroute(pattern)
                    directory = json.loads(raw)
            assert all(urlsplit(u).netloc == urlsplit(base).netloc for u in requests), "Medicare must only be contacted when a person follows the link"
            assert not errors, (width, errors)
            page.close()
        browser.close()
    print("HHA_MEDICARE_HANDOFF_BROWSER_PASS", json.dumps(ASSETS), flush=True)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="Inspect the ordinary public FacilitySignal release")
    mode.add_argument("--base", help="Override hosted release origin")
    args = parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    if args.live or args.base:
        return run((args.base or PUBLIC).rstrip("/")+"/",False)
    with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(ROOT))) as server:
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            run(f"http://127.0.0.1:{server.server_port}/",True)
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
