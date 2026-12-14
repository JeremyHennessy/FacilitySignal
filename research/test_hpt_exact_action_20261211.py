"""Compare the admitted FacilitySignal runtime with this unmerged HPT candidate in Chromium."""
import argparse
import csv
from hashlib import file_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from mimetypes import guess_type
import os
from pathlib import Path
import tarfile
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlencode, urlsplit


PIN = '5ab00ae66d9b2e857d1524f3745a82c7769bf8ebe49b905ca933fe02e0b5da0c'
SOURCE_COMMIT = 'b03ec1736483eaea2c461ffabc594d0fa2b35d0b'
PAGE_ID = '48865416757'
EDITION = '3f221b9685ce5181bda5a61d28c79ba982c3071004f82787543a74272510cee9'
P = argparse.ArgumentParser()
P.add_argument('sealed_tar', type=Path)
P.add_argument('--candidate', type=Path, default=Path('product'))
P.add_argument('--chromium', default='/usr/bin/chromium')
P.add_argument('--contract-only', action='store_true')
P.add_argument('--serve-only', action='store_true')
P.add_argument('--port', type=int, default=0)


def run(args):
    with args.sealed_tar.open('rb') as f:
        assert file_digest(f, 'sha256').hexdigest() == PIN, 'Unexpected archive'
    with tarfile.open(args.sealed_tar, 'r:') as tf:
        members = {m.name.removeprefix('./'): (m.offset_data, m.size) for m in tf if m.isfile()}
    overrides = {name: (args.candidate / name).read_bytes() for name in ('index.html', 'product.js')}
    with args.sealed_tar.open('rb') as handle:

        def read(name):
            off, size = members[name]
            return os.pread(handle.fileno(), size, off)

        marker = json.loads(read('regulatory-delivery.json'))
        assert marker['source_commit'] == SOURCE_COMMIT and marker['workflow_run'] == PAGE_ID
        assert read('product/product.js') != overrides['product.js']
        shard = json.loads(read('web/cms-hpt-enforcement/shards/AL.json'))
        assert shard['source_sha256'] == EDITION
        assigned = [row for row in shard['rows'] if row[13] == [['hospital', 'AL', '014014']]]
        qualified = sorted((x for x in assigned if x[10]), key=lambda x: x[0])
        latest = max(qualified, key=lambda x: x[10])
        exact_params = {'state': 'AL', 'case': latest[2], 'ordinal': str(latest[0]), 'edition': EDITION}
        case = [x for x in shard['rows'] if x[2] == latest[2]]
        assert latest[0] == 9158 and latest[10] == '2026-06-23' and len(case) == 3

        if args.contract_only:
            with TemporaryDirectory() as tmp:
                root = Path(tmp)
                hospital = next(x for x in json.loads(read('web/public-directory/hospital.json'))['records']
                                if x['ccn'] == '014014' and x['state'] == 'AL')
                hospital = dict(hospital, source='hospital', release='2026-11-12')
                (root / 'base.js').write_bytes(read('product/product.js'))
                fixture = dict(manifest=json.loads(read('web/cms-hpt-enforcement/manifest.json')),
                               directory=hospital, rows=shard['rows'])
                (root / 'fixture.json').write_text(json.dumps(fixture))
                subprocess.run(['node', Path(__file__).with_name('test_hpt_exact_action_contract_20261211.mjs'),
                                args.candidate / 'product.js', root / 'fixture.json', root / 'base.js'], check=True)
            return

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                mount, sep, resource = urlsplit(self.path).path.strip('/').partition('/')
                if not sep or mount not in ('before', 'after'):
                    return self.send_error(404)
                if resource == 'product':
                    resource += '/index.html'
                if resource not in members:
                    return self.send_error(404)
                basename = resource.removeprefix('product/')
                body = overrides[basename] if mount == 'after' and resource.startswith('product/') and basename in overrides else read(resource)
                self.send_response(200)
                self.send_header('Content-Type', guess_type(resource)[0] or 'application/octet-stream')
                self.send_header('Cache-Control', 'max-age=600')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
        if args.serve_only:
            print(f'Local fixture listening on port {server.server_port}', flush=True)
            server.serve_forever()
            return
        Thread(target=server.serve_forever, daemon=True).start()
        web = f'http://127.0.0.1:{server.server_port}'
        brief = '#hospital-brief?source=hospital&state=AL&ccn=014014'
        exact = '#hpt-enforcement?' + urlencode(exact_params)
        timeline = '#facility?source=hospital&state=AL&ccn=014014&timeline_source=hpt-enforcement'
        widths = (390, 768, 1024, 1440, 1920, 2560, 3440)
        try:
            from playwright.sync_api import expect, sync_playwright

            with sync_playwright() as play:
                chrome = play.chromium.launch(executable_path=args.chromium, args=['--no-sandbox'])
                page = chrome.new_page()
                rows = page.locator('#hpt-enforcement-results tbody tr')
                latest_row = page.get_by_role('row', name='Most recent qualified historical action date', exact=False)
                go = lambda v, h: page.goto(f'{web}/{v}/product/?utm_medium=fixture' + h, wait_until='domcontentloaded')
                go('before', brief)
                baseline_href = latest_row.get_by_role('link').get_attribute('href')
                assert parse_qs(urlsplit(baseline_href).fragment.partition('?')[2]) == {'state': ['AL'], 'case': [latest[2]]}
                go('before', baseline_href)
                expect(rows).to_have_count(3)
                assert [int(x) for x in rows.locator('td:first-child').all_text_contents()] == [x[0] for x in case]
                print('BASELINE: exact brief observation opened three actions', latest[2], [x[0] for x in case], flush=True)

                errors = []
                page.on('pageerror', lambda err: errors.append(str(err)))
                for width in widths:
                    page.set_viewport_size({'width': width, 'height': 1000})
                    go('after', brief)
                    expect(latest_row.get_by_role('link')).to_have_attribute('href', exact)
                    latest_row.get_by_role('link').click()
                    expect(rows).to_have_count(1)
                    expect(rows.locator('td').nth(0)).to_have_text(str(latest[0]))
                    expect(rows.locator('td').nth(8)).to_have_text(latest[10])
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                    page.reload()
                    expect(rows).to_have_count(1)
                    page.evaluate('history.back()')
                    expect(latest_row).to_be_visible()
                go('after', exact)
                with page.expect_download() as dl:
                    page.get_by_role('button', name='Export matching enforcement actions').click()
                with Path(dl.value.path()).open() as f:
                    exported = list(csv.DictReader(f))
                assert [(r['source_ordinal'], r['case_id'], r['action_date_iso'], r['source_sha256']) for r in exported] == [(str(latest[0]), latest[2], latest[10], EDITION)]
                page.get_by_role('link', name='View all actions for this investigation').click()
                expect(rows).to_have_count(3)
                go('after', timeline)
                page.locator('#hospital-timeline-results a[href="' + exact + '"]').wait_for()
                hrefs = page.locator('#hospital-timeline-results a[href*="ordinal="]').evaluate_all('(nodes) => nodes.map(n => n.getAttribute("href"))')
                assert exact in hrefs, hrefs
                expect(page.locator('#hospital-timeline-results a[href="' + exact + '"]')).to_be_visible()

                invalid = [
                    exact.replace('ordinal=9158', 'ordinal=5499'),
                    exact.replace('case=6938','case=6937'),
                    exact.replace('state=AL','state=NY'),
                    exact.replace('ordinal=9158','ordinal=09158'),
                    exact.replace('ordinal=9158','ordinal=0'),
                    exact.replace(EDITION, '0'*64),
                    exact + '&ordinal=9158',
                    exact + '&case=6938',
                    exact + '&junk=surprise',
                    exact.replace('&edition='+EDITION,''),
                    exact.replace('&ordinal=9158',''),
                ]
                for path in invalid:
                    go('after', path)
                    expect(page.get_by_text('No broader lookup was substituted.',exact=False)).to_be_visible()
                    expect(rows).to_have_count(0)
                # Same exact product revision: source notice index -> referenced action.
                go('before', '#cmp-notice')
                native_cmp = page.locator('#cmp-notice-results tbody tr')
                expect(native_cmp).to_have_count(29)
                expect(page.locator('#cmp-notice-results td:nth-child(8) a')).to_have_count(0)
                for width in widths:
                    page.set_viewport_size({'width': width, 'height': 1000})
                    go('after', '#cmp-notice')
                    expect(native_cmp).to_have_count(29)
                    expect(page.locator('#cmp-notice-results td:nth-child(8) a')).to_have_count(17)
                    expect(page.get_by_text('No exact action candidate', exact=True)).to_have_count(12)
                    notice_action = page.get_by_role('link', name='Action row 5753', exact=True)
                    expect(notice_action).to_have_attribute('href', '#hpt-enforcement?state=TX&case=25&ordinal=5753&edition='+EDITION)
                    notice_action.click()
                    expect(rows).to_have_count(1)
                    expect(rows.locator('td').nth(0)).to_have_text('5753')
                    expect(rows.locator('td').nth(8)).to_have_text('2023-04-19')
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                    page.evaluate('history.back()')
                    expect(notice_action).to_be_visible()
                assert not errors, errors
                chrome.close()
                print(json.dumps({'7_width_brief_click_reload_and_back': widths, 'negative_links': len(invalid),
                    'source_row': latest[0], 'case_action_rows': len(case), 'exact_csv_rows': len(exported),
                    'timeline_action_links': len(hrefs), 'hosted_qualification': False}), flush=True)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == '__main__':
    run(P.parse_args())
