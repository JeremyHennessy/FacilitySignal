"""Check both aggregate views, response pins, warm reloads and scoped CSVs on the real editions."""
from argparse import ArgumentParser
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright, expect
from build_combined import require
from scripts import check_nursing_review as prior
from scripts import check_snf_public_runtime as finance
from scripts import federal_context_admission as gate


def candidate(root, path):
    awards = json.loads((path/'federal-award-markets.json').read_bytes())
    sdwa = json.loads((path/'quarterly-counts.json').read_bytes())
    require(sdwa['verified'] and sdwa['receipt_sha256']==gate.WATER and sdwa['job']=='readback', 'prior readback')
    raw = gate.project(awards,sdwa['summary'])
    gate.validate(raw)
    shutil.copytree(gate.ROOT/'product',root/'product')
    (root/gate.PATH).parent.mkdir(parents=True)
    (root/gate.PATH).write_bytes(raw)
    for file in ('web/public-directory/manifest.json','web/market-summary.json','web/market-boundaries.json'):
        (root/file).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(gate.ROOT/file,root/file)


def reconcile_water(rows, w):
    all_history = 'All retained history or snapshot'
    violations = w['VIOLATIONS_ENFORCEMENT']
    visits = w['SITE_VISITS']
    expected = {
        'Reported medical service areas by system': w['system_keys'],
        'Included systems': w['eligible_keys'],
        'Unresolved system identifiers excluded': w['unresolved'],
        'Medical service area marked primary': w['primary_flag']['Y'],
        'Marked secondary': w['primary_flag']['N'],
        'Primary flag absent': w['primary_flag']['absent'],
        'Systems with visits': visits['systems'],
        'Distinct visits': visits['distinct_keys'],
        'Systems with lead or copper reports': w['LCR_SAMPLES']['systems'],
        'Lead 90th-percentile records (PB90)': w['results']['PB90'],
        'Copper 90th-percentile records (CU90)': w['results']['CU90'],
        'Reported violation and enforcement rows': violations['rows'],
        'Rows without a violation key': violations['excluded']['missing_id'],
        'Repeated rows for keyed violations': violations['repeated_rows'],
        'Distinct violations': violations['distinct_keys'],
        'Classified by EPA as health based': w['health']['Y'],
        'Violations with linked action': w['with_actions'],
        'Distinct linked actions': w['linked_actions'],
        'Violation and action pairs': w['pairs'],
    }
    labels = {'MCL':'Maximum contaminant level', 'MON':'Monitoring',
              'MR':'Monitoring and reporting', 'MRDL':'Maximum residual disinfectant level',
              'Other':'Other', 'RPT':'Reporting', 'TT':'Treatment technique'}
    expected.update({f'{labels[k]} ({k})': count for k, count in w['violations'].items()})
    reference = {(all_history, label): count for label, count in expected.items()}
    for year, visit_count, violation_count in w['years']:
        reference[str(year), 'Visit year'] = visit_count
        reference[str(year), 'Violation start year'] = violation_count
    require(len(reference) == len(rows) == 46 and
            {(r['Scope'], r['Measure']): int(r['Count']) for r in rows} == reference and
            all(r['Publisher'] == 'EPA ECHO' and r['Reference'] == 'FS-064' and
                r['Snapshot'] == w['quarter'] and r['Source SHA-256'] == w['edition']
                and r['Limitation'] for r in rows), 'complete EPA CSV parity')


def review(browser, base, width, query, data, output):
    page = browser.new_page(viewport=dict(width=width,height=900),accept_downloads=True)
    page.set_default_timeout(35000)
    def visit(key):
        page.goto(base+'product/'+query+'#commercial?context='+key, wait_until='domcontentloaded')
        page.locator('main[data-ready=commercial]').wait_for()
    def capture(name,loc):
        expect(loc).to_be_visible()
        require(page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),'overflow '+name)
        if width <= 700:
            require(loc.first.evaluate("""el => {
                const frame = el.closest('.table-scroll'), bounds = frame.getBoundingClientRect();
                return frame.scrollWidth <= frame.clientWidth + 1 &&
                    Array.from(frame.querySelectorAll('tbody td')).every(td => {
                        const rect = td.getBoundingClientRect();
                        return rect.width > 0 && rect.left >= bounds.left - 1 && rect.right <= bounds.right + 1;
                    });
            }"""), 'column outside mobile viewport '+name)
        if not query:
            loc.first.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
            page.screenshot(path=output/f'{width}-federal-{name}.png',animations='disabled')
    try:
        visit('federal-awards')
        rows = page.locator('#award-matches tbody tr')
        expect(rows).to_have_count(22)
        capture('industries',rows.first)
        if width in (390,1440):
            exported = finance.download(page,'Export award groups CSV')
            require(len(exported)==22 and sum(int(r['Award count']) for r in exported)==511,'industry counts')
            require({(r['Source SHA-256'], r['NAICS']) for r in exported} ==
                    {(m['edition'], code) for m in data['markets'].values()
                     for code, sector in m['sectors'].items() if sector['count']},
                    'all nonempty department and industry groups')
            for row in exported:
                record, = [s for s in data['markets'].values() if s['edition']==row['Source SHA-256']]
                sector = record['sectors'][row['NAICS']]
                require(row['Source']=='FS-060' and row['Award period']=='2026-10'
                        and row['Retrieved UTC']==record['retrieved'] and row['Performance region']=='National'
                        and row['Industry']==data['industries'][row['NAICS']]
                        and str(sector['reported'])==row['Amounts reported nationally']
                        and str(sector['count'])==row['Award count'] and
                        (sector['amount'] or '')==row['National sum of reported USD'],'national amounts')
        for field,value in (('industry','238220'),('agency','va'),('region','TX')):
            page.locator(f'select[name={field}]').select_option(value)
        page.get_by_role('button',name='Filter awards').click()
        expect(rows).to_have_count(1)
        expect(rows.first.locator('td').last).to_have_text('4')
        page.reload()
        expect(rows).to_have_count(1)
        capture('filtered',rows.first)
        if width in (390,1440):
            entry, = finance.download(page,'Export award groups CSV')
            require(entry['Performance region']=='TX' and entry['Award count']=='4'
                    and entry['National sum of reported USD']==entry['Amounts reported nationally']=='','geography')
        page.locator('select[name=agency]').select_option('hhs')
        page.get_by_role('button',name='Filter awards').click()
        expect(page.get_by_role('button',name='Export award groups CSV')).to_be_disabled()
        page.go_back()
        expect(rows).to_have_count(1)
        visit('medical-water')
        years = page.locator('#water-years tbody tr')
        expect(years).to_have_count(10)
        page.reload()
        expect(years.first.locator('td').last).to_have_text('1,774')
        capture('years',years.first)
        reporting = page.locator('section.panel').filter(has=page.get_by_role('heading',name='Historical visits and reporting',exact=True))
        enforcement = page.locator('section.panel').filter(has=page.get_by_role('heading',name='Violations and related actions',exact=True))
        copper = 'Copper 90th-percentile records (CU90)'
        expect(reporting.get_by_text(copper,exact=True)).to_be_visible()
        expect(reporting.get_by_text('731',exact=True)).to_be_visible()
        expect(enforcement.get_by_text(copper,exact=True)).to_have_count(0)
        if width <= 600:
            require(page.locator('#water-years').evaluate('e=>e.scrollWidth<=e.clientWidth+1'),
                    'annual EPA table must expose every column without horizontal scrolling on phones')
        categories = page.locator('#water-categories tbody tr')
        expect(categories).to_have_count(7)
        capture('categories',categories.first)
        if width in (390,1440):
            exported = finance.download(page,'Export national water counts CSV')
            reconcile_water(exported, data['water'])
            require(len(exported)==46 and {r['Source SHA-256'] for r in exported}=={data['water']['edition']},
                    'water export')
            counts = {(r['Scope'],r['Measure']):int(r['Count']) for r in exported}
            require(counts['2025','Visit year']==948 and counts['All retained history or snapshot','Distinct violations']==58111,
                    'distinct water history')
            require(counts['All retained history or snapshot',copper]==731 and
                    counts['All retained history or snapshot','Lead 90th-percentile records (PB90)']==13283,
                    'EPA analytical record counts and labels')
    finally:
        page.close()


def main():
    parser = ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--runtime',type=Path)
    mode.add_argument('--reviewed',type=Path)
    mode.add_argument('--live',action='store_true')
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    with TemporaryDirectory() as tmp:
        if args.reviewed:
            args.runtime = Path(tmp)
            candidate(args.runtime,args.reviewed)
        require(not args.runtime or not args.out.resolve().is_relative_to(args.runtime.resolve()),'proof outside runtime')
        with finance.site(args.runtime) as base:
            data = gate.validate(prior.read(base,gate.PATH,gate.DIGEST,gate.FILE['bytes']))
            with sync_playwright() as pw,pw.chromium.launch(headless=True) as browser:
                for width in finance.WIDTHS:
                    for query in ('','?utm_source=chatgpt.com'):
                        review(browser,base,width,query,data,args.out)
                if not args.live:
                    p = browser.new_page()
                    p.route('**/federal-context/summary.json*', lambda r:r.fulfill(status=200,body='{}'))
                    p.goto(base+'product/#commercial?context=federal-awards')
                    expect(p.get_by_text('Federal evidence unavailable',exact=True)).to_be_visible(timeout=30000)
                    require(p.locator('#award-matches').count()==0, 'unverified market')
                    p.close()
            report = dict(status='PASS',mode='live' if args.live else 'candidate' if args.reviewed else 'prepared',
                          widths=finance.WIDTHS,ordinary_utm_warm=True,sha256=gate.DIGEST)
            (args.out/'federal-review.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
