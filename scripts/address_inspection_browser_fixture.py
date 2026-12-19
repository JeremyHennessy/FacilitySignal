"""Public shared-address inspection journey, using the canonical browser path."""
import json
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
