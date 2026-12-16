#!/usr/bin/env bash
# Keep the pinned Playwright browser and the ordinary release tests unchanged.
set -euo pipefail
python -m playwright install chromium

probe() {
  python - <<'PY'
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto("data:text/html,%3Ctitle%3EFacilitySignal%20browser%20preflight%3C/title%3E")
    if page.title() != "FacilitySignal browser preflight":
        raise RuntimeError("Chromium launch probe did not render the expected title")
    browser.close()
PY
}

if probe; then
  echo "Pinned Chromium runs with the hosted image libraries."
else
  echo "::notice::Pinned Chromium did not start on the image. Installing its approved system dependencies once."
  python -m playwright install-deps chromium
  probe
fi
