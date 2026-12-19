"""Public shared-address inspection journey, using the canonical browser path."""
import csv
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import expect


def check_address_inspection_navigation(page, width, base, out):
    """Check provider identity, selection, real navigation, and filter preservation."""
    assert urlsplit(base).path == "/FacilitySignal/product/"
    providers = (("hospital", "021311"), ("nursing", "025010"))

    def ready(screen):
        expect(page.locator(f'main[data-ready="{screen}"]')).to_be_visible(timeout=30000)

    def score_route(expected_ccn, source, origin):
        ready("facility")
        assert parse_qs(urlsplit(page.url).fragment.split("?", 1)[1]) == {
            "source": [source], "state": ["AK"], "ccn": [expected_ccn],
            "section": ["inspections"], "return": [origin],
        }
        expect(page.locator(".dossier-header .eyebrow")).to_contain_text(f" / AK / {expected_ccn}")
        expect(page.get_by_role("tab", name="Inspections and enforcement", exact=True)).to_have_attribute(
            "aria-selected", "true")
        expect(page.locator("#answer-inspections")).to_be_visible()
        expect(page.locator("#answer-overview")).to_be_hidden()
        expect(page.get_by_role("link", name="Back to research", exact=True)).to_have_attribute("href", origin)

    contexts = (
        "#commercial?" + urlencode({"context": "reported-addresses", "source": "hospital",
                                     "state": "AK", "ccn": "021311"}),
        "#commercial?" + urlencode({"context": "reported-addresses", "state": "AK", "q": "021311",
                                     "category": "hospital", "other": "nursing"}),
    )
    seen = []
    for origin in contexts:
        page.goto(base + origin)
        ready("commercial")
        expect(page.get_by_role("heading", name="Shared reported addresses", exact=True)).to_be_visible()
        region = page.locator("#reported-address-0")
        expect(region).to_be_visible()
        expect(region.get_by_role("link", name=re.compile(r"^Review inspections for "))).to_have_count(2)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        for source, ccn in providers:
            jump = page.get_by_role("link", name=re.compile(rf"^Review inspections for .+, AK {ccn}\)$"))
            expect(jump).to_have_text("Review inspections")
            jump.focus()
            expect(jump).to_be_focused()
            page.keyboard.press("Enter")
            score_route(ccn, source, origin)
            page.go_back()
            ready("commercial")
            assert urlsplit(page.url).fragment == origin[1:]
            expect(jump).to_be_focused()
            page.go_forward()
            score_route(ccn, source, origin)
            page.get_by_role("link", name="Back to research", exact=True).click()
            ready("commercial")
            assert urlsplit(page.url).fragment == origin[1:]
            expect(jump).to_be_visible()
            expect(jump).to_be_focused()
            seen.append({"provider": f"{source}/AK/{ccn}", "address_route": origin,
                         "keyboard": True, "browser_back_forward": True, "in_app_return": True,
                         "exact_focus_restored": True})
    # Simulate focus moving to persistent search while the route is changing.
    # Capture runs before the product hashchange handler starts the async render.
    jump = page.get_by_role("link", name=re.compile(r"^Review inspections for .+, AK 025010\)$"))
    jump.click()
    score_route("025010", "nursing", contexts[-1])
    search = page.get_by_role("searchbox", name="Search providers by name, city or ID")
    page.evaluate("""() => window.addEventListener("hashchange", () => {
      document.querySelector("#global-search input").focus();
    }, {capture: true, once: true})""")
    page.get_by_role("link", name="Back to research", exact=True).click()
    ready("commercial")
    # Wait a browser frame after readiness so the return promise has settled.
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    expect(search).to_be_focused()
    expect(jump).not_to_be_focused()
    page.screenshot(path=out / f"{width}-address-inspection-entry.png", animations="disabled")
    (out / f"{width}-address-inspection-entry.json").write_text(
        json.dumps({"width": width, "journeys": seen, "preserved_existing_focus": True}, indent=2) + "\n", encoding="utf-8")


def check_address_inspection_export(page, width, base, out):
    """Reopen exported exact provider links and return to the same reported address."""
    direct = "#commercial?" + urlencode({"context": "reported-addresses", "source": "hospital",
                                          "state": "AK", "ccn": "021311"})
    filtered = "#commercial?" + urlencode({"context": "reported-addresses", "state": "AK",
                                            "q": "021311", "category": "hospital", "other": "nursing"})
    summaries = []
    for origin in (direct, filtered):
        page.goto(base + origin)
        expect(page.locator('main[data-ready="commercial"]')).to_be_visible(timeout=30000)
        with page.expect_download() as captured:
            page.get_by_role("button", name="Export matching addresses CSV", exact=True).click()
        download = captured.value
        assert download.suggested_filename == "facilitysignal-addresses.csv"
        with Path(download.path()).open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            assert reader.fieldnames == [
                "group_reference", "matching_records", "category", "ccn", "provider", "address",
                "city", "state", "zip", "directory_edition", "directory_sha256", "facility_url",
                "address_review_url", "limits", "inspection_dossier_url",
            ]
            records = list(reader)
        assert {row["ccn"] for row in records} == {"021311", "025010"} and len(records) == 2
        assert {row["address_review_url"] for row in records} == {base + direct}
        for row in records:
            target = urlsplit(row["inspection_dossier_url"])
            app = urlsplit(base)
            assert (target.scheme, target.netloc, target.path, target.query) == (app.scheme, app.netloc, app.path, app.query)
            assert target.fragment.split("?", 1)[0] == "facility"
            assert parse_qs(target.fragment.split("?", 1)[1]) == {
                "source": [row["category"]], "state": ["AK"], "ccn": [row["ccn"]],
                "section": ["inspections"], "return": [direct],
            }
            # Use a fresh page as the recipient of a shared CSV would.
            recipient = page.context.new_page()
            try:
                recipient.goto(row["inspection_dossier_url"])
                expect(recipient.locator('main[data-ready="facility"]')).to_be_visible(timeout=30000)
                expect(recipient.locator(".dossier-header .eyebrow")).to_contain_text(" / AK / " + row["ccn"])
                expect(recipient.locator("#answer-inspections")).to_be_visible()
                recipient.get_by_role("link", name="Back to research", exact=True).click()
                expect(recipient.locator('main[data-ready="commercial"]')).to_be_visible(timeout=30000)
                assert urlsplit(recipient.url).fragment == direct[1:]
            finally:
                recipient.close()
        summaries.append({"export_origin": origin, "canonical_group": direct,
                          "exact_provider_returns": sorted(row["ccn"] for row in records)})
    # A deliberately visible browser-only query must not leave with a shared file.
    page.goto(base + "?utm_source=address-fixture&ref=nonshareable-fixture" + direct)
    expect(page.locator('main[data-ready="commercial"]')).to_be_visible(timeout=30000)
    with page.expect_download() as captured:
        page.get_by_role("button", name="Export matching addresses CSV", exact=True).click()
    with Path(captured.value.path()).open(encoding="utf-8", newline="") as stream:
        tagged = list(csv.DictReader(stream))
    assert tagged == records
    assert "ref=nonshareable-fixture" in urlsplit(page.url).query
    assert all(not urlsplit(row[field]).query for row in tagged for field in
               ("facility_url", "address_review_url", "inspection_dossier_url"))
    (out / f"{width}-address-inspection-export.json").write_text(
        json.dumps({"width": width, "journeys": summaries, "browser_query_not_exported": True}, indent=2) + "\n", encoding="utf-8")


def check_individual_address_export(page, width, base, out, *, browser_query):
    """Export one visible reported address without including the other search matches."""
    origin = "#commercial?context=reported-addresses"
    page.goto(base + "?" + browser_query + origin)
    expect(page.locator('main[data-ready="commercial"]')).to_be_visible(timeout=30000)
    panels = page.locator("main section").filter(has=page.get_by_role(
        "button", name=re.compile(r"^Export this address CSV:")))
    assert panels.count() >= 2

    def read_csv(download):
        with Path(download.path()).open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            return reader.fieldnames, list(reader)

    with page.expect_download() as captured:
        page.get_by_role("button", name="Export matching addresses CSV", exact=True).click()
    headers, all_rows = read_csv(captured.value)
    assert len({row["group_reference"] for row in all_rows}) > panels.count()
    tested = []
    for i in range(2):
        panel = panels.nth(i)
        expected = panel.locator("[data-address-inspection-provider]").evaluate_all(
            "(links) => links.map(link => link.getAttribute('data-address-inspection-provider'))")
        assert len(expected) >= 2
        action = panel.get_by_role("button", name=re.compile(r"^Export this address CSV:"))
        with page.expect_download() as capture:
            action.focus()
            action.press("Enter")
        actual = capture.value
        assert actual.suggested_filename == "facilitysignal-address-" + expected[0].replace(":", "-") + ".csv"
        fields, rows = read_csv(actual)
        assert fields == headers
        assert [":".join((row["category"], row["state"], row["ccn"])) for row in rows] == expected
        assert rows == [row for row in all_rows if row["group_reference"] == expected[0]]
        assert urlsplit(page.url).fragment == origin[1:]
        assert urlsplit(page.url).query == browser_query
        assert all(not urlsplit(row[field]).query for row in rows for field in
                   ("facility_url", "address_review_url", "inspection_dossier_url"))
        tested.append({"group": expected[0], "records": len(rows), "exact_batch_subset": True, "keyboard": True})
    assert tested[0]["group"] != tested[1]["group"]
    (out / f"{width}-individual-address-export.json").write_text(
        json.dumps({"width": width, "all_export_rows": len(all_rows), "groups": tested, "browser_query_not_exported": True}, indent=2) + "\n", encoding="utf-8")
