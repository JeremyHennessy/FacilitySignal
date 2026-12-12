"""Run the FS-025 exact survey-event journey against the accepted Pages overlay."""
import argparse
import csv
from hashlib import file_digest, sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from mimetypes import guess_type
import os
from pathlib import Path
import tarfile
from threading import Thread
from urllib.parse import urlencode, urlsplit

TAR_SHA256 = '5ab00ae66d9b2e857d1524f3745a82c7769bf8ebe49b905ca933fe02e0b5da0c'
MAIN = 'b03ec1736483eaea2c461ffabc594d0fa2b35d0b'
RUN = '48865416757'
EDITION = '87be909585e91ce0c2bf97586944e79eb640fc338dab5b7d54b9bc8c93be9bbb'
CCN, EVENT, OTHER, DATE = '01C0001056', '1E316F-H1', '1E316F-L1', '2026-02-11'
WIDTHS = (390, 768, 1024, 1440, 1920, 2560, 3440)
LIST = '#additional-regulatory?' + urlencode({'sid': 'FS-025', 'ccn': CCN})
EXACT = LIST + '&' + urlencode({'asc_event': EVENT, 'asc_date': DATE, 'asc_pin': EDITION})


def run(args):
    with args.seal.open('rb') as f:
        assert file_digest(f, 'sha256').hexdigest() == TAR_SHA256
    with tarfile.open(args.seal, 'r:') as tar:
        files = {m.name.removeprefix('./'): (m.offset_data, m.size) for m in tar if m.isfile()}
    override = {f'product/{a}': (args.product / a).read_bytes() for a in ('index.html', 'product.js')}
    for key in ('product.css', 'client.css'):
        assert key.encode() in override['product/index.html']
    assert sha256(override['product/product.js']).hexdigest()[:16].encode() in override['product/index.html']
    with args.seal.open('rb') as data:

        def member(path):
            offset, size = files[path]
            return os.pread(data.fileno(), size, offset)

        marker = json.loads(member('regulatory-delivery.json'))
        assert marker['source_commit'] == MAIN and marker['workflow_run'] == RUN
        assert member('product/product.js') != override['product/product.js']
        folder = 'web/cms-qcor-extension/'
        manifest = json.loads(member(folder + 'manifest.json'))
        name = 'FS-025-00'
        blob = member(folder + 'shards/' + name + '.json')
        assert sha256(blob).hexdigest() == manifest['shards'][name]['sha256']
        public = json.loads(blob)['records'][CCN]['rows']
        expected = [r for r in public if r[1:3] == [EVENT, DATE]]
        other = [r for r in public if r[1:3] == [OTHER, DATE]]
        assert len(public) == 16 and len(other) == 7 and [r[0] for r in expected] == list(range(388, 393))

        class Pages(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                mount, slash, path = urlsplit(self.path).path.strip('/').partition('/')
                if not slash or mount not in ('before', 'after'):
                    return self.send_error(404)
                if path == 'product':
                    path = 'product/index.html'
                if path not in files:
                    return self.send_error(404)
                body = override[path] if mount == 'after' and path in override else member(path)
                self.send_response(200)
                self.send_header('Content-Type', guess_type(path)[0] or 'application/octet-stream')
                self.send_header('Cache-Control', 'max-age=600')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        if args.check_contract_only:
            print('SEALED_ASC_BROWSER_FIXTURE_CONTRACT_PASS', len(public), [r[0] for r in expected])
            return

        from playwright.sync_api import expect, sync_playwright
        server = ThreadingHTTPServer(('127.0.0.1', 0), Pages)
        Thread(target=server.serve_forever, daemon=True).start()
        host = f'http://127.0.0.1:{server.server_port}'
        try:
            with sync_playwright() as play:
                browser = play.chromium.launch(executable_path=args.chromium)
                page = browser.new_page(accept_downloads=True)
                errors = []
                page.on('pageerror', lambda exc: errors.append(str(exc)))
                go = lambda layer, url: page.goto(f'{host}/{layer}/product/?utm_medium=fixture'+url, wait_until='domcontentloaded')
                listed = page.locator('#extension-qcor-results tbody tr')
                details = page.locator('#asc-survey-event-rows tbody tr')
                matches = lambda name: page.locator('#extension-qcor-results').get_by_role('link', name=name, exact=True)
                go('before', LIST)
                expect(listed).to_have_count(16)
                expect(matches(EVENT)).to_have_count(0)
                for width in WIDTHS:
                    page.set_viewport_size({'width': width, 'height': 1000})
                    go('after', LIST)
                    expect(listed).to_have_count(16)
                    expect(matches(EVENT)).to_have_count(5)
                    expect(matches(EVENT).first).to_have_attribute('href', EXACT)
                    matches(EVENT).first.press('Enter')
                    expect(details).to_have_count(5)
                    assert details.locator('td:first-child').all_text_contents() == [str(r[0]) for r in expected]
                    assert details.locator('td:nth-child(2)').all_text_contents() == [EVENT]*5
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                    page.reload(wait_until='domcontentloaded')
                    expect(details).to_have_count(5)
                    page.evaluate('history.back()')
                    expect(listed).to_have_count(16)
                    page.evaluate('history.forward()')
                    expect(details).to_have_count(5)
                    if args.screenshots and width in (390, 1440):
                        args.screenshots.mkdir(parents=True, exist_ok=True)
                        page.screenshot(path=args.screenshots / f'asc-exact-{width}.png', full_page=True)
                with page.expect_download() as waiting:
                    page.get_by_role('button', name='Export this exact ASC survey event').click()
                with Path(waiting.value.path()).open(encoding='utf-8', newline='') as f:
                    export = list(csv.DictReader(f))
                assert [(int(r['source_ordinal']),r['survey_event_id'],r['survey_date'],r['row_kind']) for r in export] == [tuple(r) for r in expected]
                assert all(r['source_ccn']==CCN and not r['source_state'] and r['source_sha256']==EDITION for r in export)
                with page.expect_download() as waiting:
                    page.get_by_role('link', name='Return to ASC source records').click()
                    expect(listed).to_have_count(16)
                    page.get_by_role('button', name='Export matching additional QCOR records').click()
                with Path(waiting.value.path()).open(encoding='utf-8', newline='') as f:
                    assert len(list(csv.DictReader(f))) == 16
                matches(OTHER).first.click()
                expect(details).to_have_count(7)
                for invalid in (EXACT.replace(EDITION,'0'*64),EXACT.replace(DATE,'2026-02-12'),
                                EXACT+'&asc_event='+EVENT,EXACT.replace(CCN,'01C9999999'),
                                EXACT.replace('&asc_pin='+EDITION,''),EXACT.replace('FS-025','FS-023')):
                    go('after', invalid)
                    expect(page.get_by_text('Broader records were not substituted.', exact=False)).to_be_visible()
                    expect(details).to_have_count(0)
                    expect(page.get_by_role('button',name='Export this exact ASC survey event')).to_have_count(0)
                assert not errors, errors
                print('ASC_SURVEY_BROWSER_PASS', len(WIDTHS), '5 exact observations, 16 original, 7 same-date sibling')
        finally:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('seal', type=Path)
    p.add_argument('--product', type=Path, default=Path('product'))
    p.add_argument('--chromium', default='/usr/bin/chromium')
    p.add_argument('--screenshots', type=Path)
    p.add_argument('--check-contract-only', action='store_true')
    run(p.parse_args())
