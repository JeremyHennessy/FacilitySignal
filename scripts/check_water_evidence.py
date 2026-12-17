"""Verify source-bound searches, comparisons and CSVs against the prepared or live edition."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import sync_playwright,expect
from build_combined import require
from scripts import check_nursing_review as prior
from scripts import check_snf_public_runtime as finance
from scripts import institutional_refresh_admission as gate

projection = gate.projection
w = projection.w


def fixture(root):
    require(os.environ.get('GITHUB_EVENT_NAME')=='pull_request' and not os.environ.get('AZURE_STORAGE_KEY'),
            'unprivileged PR only')
    rows = []
    properties = {}
    data = {'directories':w.directory()[1],'contract':w.PIN,'summary':{'held':[]},
            'provenance':{id:dict(dataset=id,rows_updated_utc='2026-10-01',finished='2026-12-01') for id in w.ORDER},
            'care_sites':rows,'properties':properties,
            'distribution':[dict(source_row='sample-'+str(i),borough='Brooklyn',sampledatetime=f'2026-09-{day:02d}T{hour}:00:00.000',
                                 analyte='Illustrative result',final='<0.2',units='Test units',
                                 sample_type='Prefinished',resultstatus='Warning')
                            for i,(day,hour) in enumerate(((1,'00'),(1,'23'),(2,'00')),1)],
            'incidence':dict(edition='2026-07-08',publisher='Test',scope='Fixture only',disclaimer='Test',
                columns=['area','year','rate','status','row'],series={
                    name:dict(sha256='1'*64,rows=[[k,y,'0.42','Provisional' if y>=2024 else 'Observed',i]
                        for i,(k,y) in enumerate((k,y) for k in areas for y in years)])
                    for name,areas,years in [('national',['US'],range(2000,2026)),
                    ('jurisdictions',['NEW YORK CITY']+['AREA '+str(i) for i in range(51)],range(2014,2026))]})}
    for i in (1,2):
        site = dict(source_row='site-'+str(i),facname='Example Community University General Hospital '+str(i),
                    factype='HOSPITAL',facsubgrp='HOSPITALS AND CLINICS',bin='123456'+str(i),
                    bbl='100010000'+str(i),boro='Manhattan',address='1 Test Street',zipcode='10010')
        k = w.property_key(site,'FS-182')
        rows.append(dict(site=site,property_key=k,address_candidates=[]))
        properties[k] = dict(records={id:[dict(source_row='record~'+str(i),bin=site['bin'],bbl=site['bbl'],
            borough='MANHATTAN',block='10',lot=str(i),system_id='0000000001',activeequipment='0',
            violation_code='CODE',sampledates=', '.join(['01/01/2026']*40),inspection_date='2026-01-01T00:00:00.000')]
            for id in projection.HEADERS if id!='FS-184'})
    raw,_ = projection.evaluate(data)
    pin = sha256(raw).hexdigest()
    require(pin!=gate.DIGEST,'fixture identity')
    target = root/gate.PATH
    target.parent.mkdir(parents=True)
    target.write_bytes(raw)
    for f in (gate.ROOT/'web').iterdir():
        (root/'web'/f.name).symlink_to(f,target_is_directory=f.is_dir())
    shutil.copytree(gate.ROOT/'product',root/'product')
    js = root/'product/product.js'
    require(js.read_text().count(gate.DIGEST)==1,'one water pin')
    from scripts.water_history_admission import rules
    policy = rules()
    dest = root/'web/water-history'
    dest.mkdir()
    city = policy['FS-184']['months']['2025-10']
    month = dict(source='FS-184',dataset='bkwf-xfky',month='2025-10',version=1,
                 columns=policy['FS-184']['fields'], rows=[
                     ['sample-oct','2025-10-02T09:00:00.000',None,'Illustrative','Example','< 1',None,'Warning']])
    reports = dict(onset=[['2000',4,2,1]],area=[['Example',4,2]],classification=[['confirmed',2]])
    code = js.read_text().replace(gate.DIGEST,pin)
    for name,body,digest in [('2025-10',month,city['sha256']),('reports',reports,policy['FS-195']['sha256'])]:
        blob = w.encode(body)
        (dest/(name+'.json')).write_bytes(blob)
        require(code.count(digest)==1,'one history pin')
        code = code.replace(digest,sha256(blob).hexdigest())
    js.write_text(code.replace('",21054]', '",1]'))
    return w.decode(raw),pin


def verify_browser(browser,base,width,utm,data,pin,out):
    ctx = browser.new_context(viewport={'width':width,'height':960},service_workers='block',accept_downloads=True)
    page = ctx.new_page()
    page.set_default_timeout(45000)
    errors = []
    page.on('pageerror',lambda error:errors.append(str(error)))
    def find(role,name):
        return page.get_by_role(role,name=name,exact=True)
    def publisher_link(card,code):
        link=card.get_by_role('link',name='Open current NYC Open Data dataset',exact=True)
        official={'FS-094':'https://data.cityofnewyork.us/City-Government/NYC-Cooling-Tower-Registrations/y4fw-iqfr',
                  'FS-095':'https://data.cityofnewyork.us/Health/NYC-Cooling-Tower-System-Inspection-Results/f9wb-g8mb/data'}
        if pin==gate.DIGEST:
            expect(link).to_have_attribute('href',official[code])
            expect(link).to_have_attribute('target','_blank')
            expect(link).to_have_attribute('rel','noopener noreferrer')
            expect(card.get_by_text('The publisher dataset may have changed since this retained edition.',exact=False)).to_be_visible()
        else:
            expect(link).to_have_count(0)
    def capture(name,loc):
        loc.first.wait_for()
        require(page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),'water viewport overflow '+name)
        if out and not utm:
            loc.first.evaluate("e=>e.scrollIntoView({block:'center',behavior:'instant'})")
            page.screenshot(path=out/f'{width}-water-{name}.png',animations='disabled')
    def visit(**params):
        page.goto('about:blank')
        page.goto(base+'product/'+utm+'#commercial?'+urlencode(dict(context='building-water',**params)),
                  wait_until='domcontentloaded')
        page.locator('main[data-ready=commercial]').wait_for()
    try:
        visit()
        sites = find('region','New York City sites')
        expect(sites.locator('tbody tr')).to_have_count(min(25,len(data['sites'])))
        capture('sites',sites)
        page.locator('select[name=family]').select_option('FS-094')
        find('button','Find city sites').click()
        valid = [s for s in data['sites'] if data['properties'].get(s[-2],{}).get('FS-094')]
        expect(sites.locator('tbody tr')).to_have_count(min(25,len(valid)))
        records = finance.download(page,'Export matching sites CSV')
        require({s[0] for s in valid}=={r['row'] for r in records} and all(r['evidence_sha256']==pin for r in records),
                'site export population')
        review = finance.download(page,'Export cooling tower review CSV')
        pairs = {site[-2] for site in valid}
        expected = {}
        for pair in pairs:
            for index, code in enumerate(('FS-094','FS-095')):
                for row in data['properties'][pair].get(code,[]):
                    system = str(row[data['columns'][code].index('system_id')] or '').strip()
                    expected.setdefault((pair,system),[0,0])[index] += 1
        actual = {(entry['building_lot'],entry['system_id']):
                  [int(entry['registration_rows']),int(entry['inspection_rows'])] for entry in review}
        require(len(actual)==len(review) and actual==expected and all(
            entry['evidence_sha256']==pin and
            set(entry['matching_city_site_rows'].split(' | '))==
            {site[0] for site in valid if site[-2]==entry['building_lot']}
            for entry in review),'tower review preserves unique pairs, source counts and matching site rows')
        def check_tower_summary(expected_rows, tag):
            heading = find('heading','Cooling tower evidence for matching sites')
            if not expected_rows:
                expect(heading).to_have_count(0)
                return
            expect(heading).to_be_visible()
            labels = [
                'Building/lot pairs with tower evidence','Registered building/lot + system ID groups',
                'Registered groups also in inspection source','Inspection-only building/lot + system ID groups',
                'Original registration rows','Original inspection rows','Original rows without a linkable system ID',
            ]
            values = [
                len({pair for pair,_ in expected_rows}),
                sum(bool(system) and reg>0 for (_,system),(reg,ins) in expected_rows.items()),
                sum(bool(system) and reg>0 and ins>0 for (_,system),(reg,ins) in expected_rows.items()),
                sum(bool(system) and not reg and ins>0 for (_,system),(reg,ins) in expected_rows.items()),
                sum(reg for reg,ins in expected_rows.values()),sum(ins for reg,ins in expected_rows.values()),
                sum(reg+ins for (_,system),(reg,ins) in expected_rows.items() if not system),
            ]
            facts = heading.evaluate("e=>[...e.nextElementSibling.querySelectorAll('dt,dd')].map(n=>n.textContent)")
            require(facts[::2]==labels and [int(s.replace(',','')) for s in facts[1::2]]==values,
                    'tower summary matches distinct source grains: '+tag)
            capture(tag,heading)
        check_tower_summary(expected,'tower-source-coverage')
        anchor = sites.locator('tbody tr').first.locator('a')
        href = anchor.get_attribute('href')
        selected_scope = parse_qs(page.evaluate('location.hash').partition('?')[2])
        opened = parse_qs(href.partition('?')[2])
        require(parse_qs(opened['back'][0]) == {'family':['FS-094']},'exact site search return bookmark')
        for item in records:
            target=urlsplit(item['site_url'])
            require(not target.query and target.fragment.startswith('commercial?')
                    and parse_qs(target.fragment.partition('?')[2])==dict(context=['building-water'],family=['FS-094'],
                        site=[item['row']],back=['family=FS-094']),'site CSV link retains family and return without tracking')
        anchor.click()
        details = page.locator('#water-property-records')
        expect(details).to_be_visible()
        record = next(s for s in valid if opened['site']==[s[0]])
        group = data['properties'][record[-2]]
        capture('dates',details)
        page.reload(wait_until='domcontentloaded')
        expect(details).to_be_visible()
        exported = finance.download(page,'Export building records CSV')
        require([r[0] for r in group['FS-094']]==[r['row'] for r in exported]
                and all(r['building_lot']==record[-2] and r['evidence_sha256']==pin for r in exported),'tower rows')
        record_link = details.locator('details[open]').get_by_role('link',name='Open exact source row '+exported[0]['row'],exact=True)
        if not record_link.count():
            # The on-screen order is by reported registration date, not publisher row order.
            record_link = details.locator('details[open]').get_by_role('link',name='Open exact source row',exact=False)
        exact_href = record_link.get_attribute('href')
        exact_params = parse_qs(exact_href.partition('?')[2])
        require(exact_params['pack']==[pin] and exact_params['site']==[record[0]] and exact_params['family']==['FS-094'],
                'edition-bound exact city link')
        detail_list_hash = page.evaluate('location.hash')
        expected_ids = [r['row'] for r in exported if r['row']]
        expected_ids = [v for v in expected_ids if expected_ids.count(v) == 1]
        index = finance.download(page,'Export links to building source rows (CSV)')
        require([r['source_row'] for r in index]==expected_ids,'linked CSV preserves source rows and order')
        live_origin = urlsplit(page.url)
        for row in index:
            target = urlsplit(row['record_url'])
            view,_,query = target.fragment.partition('?')
            params = parse_qs(query)
            original = next(r for r in exported if r['row']==row['source_row'])
            require((target.scheme,target.netloc,target.path,target.query)==(live_origin.scheme,live_origin.netloc,live_origin.path,'')
                    and view=='commercial' and params=={**exact_params,'record':[row['source_row']]}
                    and row['city_site_row']==record[0] and row['site_building_lot']==record[-2]
                    and all(row[key]==original[key] for key in ('source_dataset','source_updated_utc','evidence_sha256','scope')),
                    'linked register stays inside exact building source scope')
        exact_export = next(r['record_url'] for r in index if r['source_row']==exact_params['record'][0])
        capture('building-source-row-links', details.get_by_role('button',name='Export links to building source rows (CSV)',exact=True))
        page.goto(exact_export,wait_until='domcontentloaded')
        exact_card = page.locator('#water-exact-record')
        expect(exact_card).to_be_visible()
        publisher_link(exact_card,'FS-094')
        capture('exact-tower-row',exact_card.locator('h2'))
        exact_csv = finance.download(page,'Export exact city record CSV')
        require(exact_csv==[next(r for r in exported if r['row']==exact_params['record'][0])],'exact city CSV equals one unchanged source row')
        page.reload(wait_until='domcontentloaded')
        expect(exact_card).to_be_visible()
        find('link','Return to building records').click()
        expect(details).to_be_visible()
        def same_scope(before,after):
            name,_,query = before.partition('?')
            new_name,_,new_query = after.partition('?')
            return name==new_name and parse_qs(query,keep_blank_values=True)==parse_qs(new_query,keep_blank_values=True)
        require(same_scope(detail_list_hash,page.evaluate('location.hash')),'return to exact building records')
        # The initial filter may be implicit. Return must not convert that bookmark into an explicit choice.
        if width in (390,1440):
            visit(site=record[0])
            expect(details).to_be_visible()
            inferred_scope=page.evaluate('location.hash')
            implicit=details.locator('details[open]').get_by_role('link',name='Open exact source row',exact=False)
            implicit.click()
            expect(exact_card).to_be_visible()
            find('link','Return to building records').click()
            expect(details).to_be_visible()
            require(same_scope(inferred_scope,page.evaluate('location.hash')),'return without inventing a family filter')
            page.goto(base+'product/'+utm+detail_list_hash,wait_until='domcontentloaded')
            expect(details).to_be_visible()
            details.locator('details[open]').get_by_role('link',name='Open exact source row',exact=False).click()
            expect(exact_card).to_be_visible()
            find('link','Return to building records').click()
            expect(details).to_be_visible()
        page.go_back()
        expect(exact_card).to_be_visible()
        page.go_forward()
        expect(details).to_be_visible()
        second = next(s for s in data['sites'] if s[0]!=record[0])
        for changes in ({'pack':'0'*64}, {'record':'record-not-in-edition'}, {'site':second[0]}, {'from_family':'FS-095'}):
            bad = dict((key,exp[0]) for key,exp in exact_params.items())
            bad.update(changes)
            page.goto(base+'product/'+utm+'#commercial?'+urlencode(bad),wait_until='domcontentloaded')
            expect(page.locator('main[data-ready=error]')).to_be_visible()
            expect(exact_card).to_have_count(0)
        page.goto(base+'product/'+utm+detail_list_hash,wait_until='domcontentloaded')
        expect(details).to_be_visible()
        page.locator('select[name=other]').select_option(second[0])
        find('button','Compare sites').click()
        comparison = find('region','Property comparison')
        expect(comparison).to_contain_text(second[2])
        if width <= 650:
            compare_scroll = page.locator('#water-compare')
            require(compare_scroll.evaluate("""el => {const third=el.querySelector('tbody tr td:nth-child(3)');
                const r=third.getBoundingClientRect(), b=el.getBoundingClientRect();
                return el.scrollWidth<=el.clientWidth+1 && r.left>=b.left && r.right<=b.right+1;
            }"""),'compare both records at once without sideways scrolling')
            capture('comparison-header',compare_scroll.locator('thead'))
        capture('comparison',comparison)
        find('link','Return to city sites').click()
        expect(sites.locator('tbody tr')).to_have_count(min(25,len(valid)))
        expect(page.locator('select[name=family]')).to_have_value('FS-094')
        require(parse_qs(page.evaluate('location.hash').partition('?')[2])==selected_scope,'return to same filter scope')
        page.go_back()
        expect(comparison).to_contain_text(second[2])
        page.go_forward()
        expect(page.locator('select[name=family]')).to_have_value('FS-094')
        if pin==gate.DIGEST:
            visit(q='1086515',family='FS-094')
            selected_towers = {key: counts for key,counts in expected.items() if key[0]=='1086515/1009620100'}
            require(bool(selected_towers),'sealed Bellevue tower fixture')
            check_tower_summary(selected_towers,'tower-source-coverage-bellevue')
            if width in (390,1440):
                page.reload()
                expect(page.locator('input[name=q]')).to_have_value('1086515')
                check_tower_summary(selected_towers,'tower-source-coverage-bellevue-reload')
        if pin==gate.DIGEST and width in (390,1440):
            scope=dict(source='nursing',ccn='335570',q='Amsterdam Nursing Home',family='FS-094')
            visit(**scope)
            provider_return=find('link','Return to provider')
            expect(provider_return).to_have_attribute('href','#facility?source=nursing&state=NY&ccn=335570')
            inline=find('link','AMSTERDAM NURSING HOME CORP (1992)').get_attribute('href')
            scoped=finance.download(page,'Export matching sites CSV')
            require(len(scoped)==1 and scoped[0]['row']=='row-hgzn_zdf3-9zs4','provider-scoped city site CSV grain')
            target=urlsplit(scoped[0]['site_url'])
            require(not target.query and '#'+target.fragment==inline,'provider CSV and list open identical clean context')
            page.goto(scoped[0]['site_url'],wait_until='domcontentloaded')
            expect(details.get_by_role('heading',name='Cooling tower registrations',exact=True)).to_be_visible()
            find('link','Return to city sites').click()
            expect(provider_return).to_be_visible()
            require(parse_qs(page.evaluate('location.hash').partition('?')[2])
                    =={k:[v] for k,v in dict(context='building-water',**scope).items()},'scoped return retained')
            find('link','Clear filters').click()
            expect(provider_return).to_be_visible()
            expect(page.locator('select[name=family]')).to_have_value('')
            expect(page.locator('input[name=q]')).to_have_value('')
            require(parse_qs(page.evaluate('location.hash').partition('?')[2])
                    =={'context':['building-water'],'source':['nursing'],'ccn':['335570']},'clear filters retains provider')
            capture('provider-site-scope',find('heading','CMS address review'))
        if not utm:
            extra = ('FS-188','FS-189','FS-190','FS-191','FS-192','FS-193') if pin==gate.DIGEST else ()
            def expected_records(site,code):
                records = data['properties'].get(site[-2],{})
                if code=='FS-189':
                    return data['parcels'][site[-2].split('/')[1]] if records.get('FS-188') else []
                return records.get(code,[])
            for code in ('FS-095','FS-183','FS-185','FS-186',*extra):
                sample = next(r for r in data['sites'] if expected_records(r,code))
                visit(site=sample[0],family=code)
                capture(code,details)
                if width in (390,1440):
                    selected = finance.download(page,'Export building records CSV')
                    require([r['row'] for r in selected]==[r[0] for r in expected_records(sample,code)],'city row identity')
                    if code=='FS-095' or pin==gate.DIGEST:
                        choice = details.locator('details[open]').get_by_role('link',name='Open exact source row',exact=False)
                        params = parse_qs(choice.get_attribute('href').partition('?')[2])
                        require(params['pack']==[pin] and params['family']==[code] and params['site']==[sample[0]],
                                'property, family and edition')
                        choice.click()
                        expect(exact_card).to_be_visible()
                        if code=='FS-095':
                            publisher_link(exact_card,code)
                        else:
                            expect(exact_card.get_by_role('link',name='Open current NYC Open Data dataset')).to_have_count(0)
                            expect(exact_card).to_contain_text(data['sources'][code]['dataset'])
                            capture('exact-'+code,exact_card.locator('h2'))
                        exact, = finance.download(page,'Export exact city record CSV')
                        original, = [r for r in selected if r['row']==params['record'][0]]
                        require(exact==original and exact['building_lot']==(sample[-2].split('/')[1] if code=='FS-189'
                                else sample[-2]), 'selected row and correct parcel or property scope')
                        find('link','Return to building records').click()
                        expect(details).to_be_visible()
        if pin==gate.DIGEST:
            find('link','Permit history').click()
            permits = find('region','Matching city permits')
            expect(permits).to_be_visible()
            all_permits = [r for g in data['properties'].values() for r in g.get('FS-192',[])]
            plumbing = [r for r in all_permits if r[4]=='Plumbing']
            require(len(all_permits)==data['summary']['records']['FS-192'] and plumbing,'verified permit census')
            expect(page.locator('main')).to_contain_text(f'{len(all_permits):,}')
            page.locator('select[name=trade]').select_option('Plumbing')
            find('button','Filter permits').click()
            expect(page.locator('main')).to_contain_text(f'{len(plumbing):,}')
            expect(page.locator('main')).to_contain_text(f"{len({r[1] for r in plumbing}):,}")
            page.locator('select[name=reason]').select_option('Renewal Permit with Changes')
            find('button','Filter permits').click()
            expected = {r[0]:(k,r) for k,g in data['properties'].items() for r in g.get('FS-192',[])
                        if r[4]=='Plumbing' and r[3]=='Renewal Permit with Changes'}
            require(len(expected)==sum(r[3]=='Renewal Permit with Changes' for r in plumbing)>0,'unique plumbing renewals')
            expect(page.locator('main').get_by_text(f'{len(expected):,}',exact=True).first).to_be_visible()
            capture('permits',permits.locator('tbody tr').first)
            require(permits.evaluate('(e)=>e.scrollWidth<=e.clientWidth+1 && [...e.querySelectorAll("td")].every(c=>c.clientWidth>0&&c.scrollWidth<=c.clientWidth+1)'),'all permit columns fit')
            if width in (390,1440):
                exported = finance.download(page,'Export matching permits CSV')
                require(len(exported)==len(expected) and {r['row'] for r in exported}==set(expected),'filter and unique rows')
                for item in exported:
                    k,row = expected[item['row']]
                    require(item['building_lot']==k and item['evidence_sha256']==pin and
                            item['city_dataset']==data['sources']['FS-192']['dataset'] and
                            set(item['city_site_rows'].split(' | '))=={s[0] for s in data['sites'] if s[-2]==k}
                            and all(item[c]==(value or '') for c,value in zip(data['columns']['FS-192'],row,strict=True)),
                            'permit source, fields and all matching city site keys')
            before = page.evaluate('location.hash')
            chosen = permits.locator('tbody tr').first.locator('a')
            query = parse_qs(chosen.get_attribute('href').partition('?')[2])
            k,row = expected[query['record'][0]]
            chosen.click()
            permit = page.locator('#city-permit')
            expect(permit).to_contain_text(row[0])
            expect(permit).to_contain_text(k)
            capture('permit-row',permit.get_by_role('heading').first)
            if width in (390,1440):
                exact, = finance.download(page,'Export exact permit CSV')
                require(exact['row']==row[0] and exact['building_lot']==k,'exact permit CSV')
            find('link','Return to permit results').click()
            expect(permits).to_be_visible()
            require(same_scope(before,page.evaluate('location.hash')),'preserve permit filters')
            page.reload(wait_until='domcontentloaded')
            expect(page.locator('select[name=trade]')).to_have_value('Plumbing')
            expect(page.locator('select[name=reason]')).to_have_value('Renewal Permit with Changes')
            chosen.click()
            permit.locator('a[href*="site="]').first.click()
            expect(exact_card).to_contain_text(row[0])
            expect(exact_card).to_contain_text(k)
        find('link','Distribution results').click()
        samples = find('region','Distribution measurements')
        expect(samples).to_be_visible()
        param = next(row[4] for row in data['distribution'] if row[4])
        page.locator('select[name=analyte]').select_option(param)
        find('button','Filter water results').click()
        expect(
               page.get_by_role('heading',name='matching observation',exact=False)).to_be_visible()
        capture('supply',samples)
        if width in (390,1440):
            source = [row for row in data['distribution'] if row[4]==param]
            selected = finance.download(page,'Export water results CSV')
            require({r['row'] for r in selected}=={r[0] for r in source},'distribution filter')
        if pin==gate.DIGEST:
            visit(view='supply')
            page.locator('select[name=resultstatus]').select_option('Warning')
            find('button','Filter water results').click()
            expect(samples.locator('tbody tr')).to_have_count(14)
            find('link','Clear measurement filters').click()
            expect(page.locator('select[name=resultstatus]')).to_have_value('')
            page.locator('select[name=boro]').select_option('unreported')
            page.locator('select[name=sample_type]').select_option('Prefinished')
            page.locator('select[name=resultstatus]').select_option('Warning')
            find('button','Filter water results').click()
            expected = {r[0]:r for r in data['distribution'] if not r[2] and r[3]=='Prefinished' and r[7]=='Warning'}
            expect(samples.locator('tbody tr')).to_have_count(len(expected))
            before = page.evaluate('location.hash')
            chosen = samples.locator('tbody tr').first.locator('a')
            q = parse_qs(chosen.get_attribute('href').partition('?')[2])
            require(q['pack']==[pin] and q['record'][0] in expected,'measurement edition and filter scope')
            chosen.click()
            measure = page.locator('#water-measurement')
            expect(measure).to_contain_text(q['record'][0])
            expect(measure).to_contain_text('Not reported')
            expect(measure).to_contain_text('bkwf-xfky')
            capture('measurement',measure.locator('h2'))
            if width in (390,1440):
                page.reload(wait_until='domcontentloaded')
                expect(measure).to_be_visible()
                value, = finance.download(page,'Export exact measurement CSV')
                require([value[k] for k in data['columns']['FS-184']]==[v or '' for v in expected[q['record'][0]]]
                        and value['building_lot']=='' and value['evidence_sha256']==pin,'exact public supply row')
            find('link','Return to water results').click()
            expect(samples.locator('tbody tr')).to_have_count(len(expected))
            require(same_scope(before,page.evaluate('location.hash')),'measurement return filters')
            if width in (390,1440) and not utm:
                for delta in ({'pack':'0'*64},{'boro':'Queens'},{'record':'absent'}):
                    bad = {k:v[0] for k,v in q.items()}
                    bad.update(delta)
                    page.goto(base+'product/#commercial?'+urlencode(bad))
                    expect(page.locator('main[data-ready=error]')).to_be_visible()
                    expect(measure).to_have_count(0)
                visit(view='supply',sample_type='Prefinished',boro='Queens')
                expect(page.get_by_role('heading',name='0 matching observations',exact=True)).to_be_visible()
                expect(find('button','Export water results CSV')).to_have_count(0)
        if width in finance.WIDTHS:
            sample_day = next(r[1].split('T')[0] for r in data['distribution'] if r[7]=='Warning')
            visit(view='supply',resultstatus='Warning')
            page.locator('input[name=sample_from]').fill(sample_day)
            page.locator('input[name=sample_to]').fill(sample_day)
            find('button','Filter water results').click()
            matching = {r[0]:r for r in data['distribution'] if r[7]=='Warning' and r[1].split('T')[0]==sample_day}
            expect(samples.locator('tbody tr')).to_have_count(len(matching))
            require({r['row'] for r in finance.download(page,'Export water results CSV')}==matching.keys(),
                    'report-date range scopes whole CSV')
            capture('supply-reported-date',samples)
            for selector in ('input[name=sample_from]','input[name=sample_to]'):
                require(page.locator(selector).evaluate('e=>e.getBoundingClientRect().right<=innerWidth+1'),
                        'sample date control outside viewport')
            start = page.evaluate('location.hash')
            link_date = samples.locator('tbody tr').first.locator('a')
            params = parse_qs(link_date.get_attribute('href').partition('?')[2])
            require(params['sample_from']==params['sample_to']==[sample_day] and
                    params['record'][0] in matching,'report date carried in exact source link')
            link_date.click()
            expect(page.locator('#water-measurement')).to_contain_text(params['record'][0])
            find('link','Return to water results').click()
            expect(samples.locator('tbody tr')).to_have_count(len(matching))
            require(same_scope(start,page.evaluate('location.hash')),'return preserves report dates')
            page.reload(wait_until='domcontentloaded')
            expect(page.locator('input[name=sample_from]')).to_have_value(sample_day)
            expect(page.locator('input[name=sample_to]')).to_have_value(sample_day)
            page.goto(base+'product/'+utm+'#commercial?context=building-water&view=supply&sample_from=2026-09-03&sample_to=2026-09-01',wait_until='domcontentloaded')
            expect(page.locator('main[data-ready=error]')).to_contain_text('Invalid sample date range')
            visit(view='supply')
        if width in finance.WIDTHS:
            real = pin==gate.DIGEST
            visit(view='supply')
            page.locator('select[name=month]').select_option('2025-10')
            find('button','Open month').click()
            expect(page.get_by_text('21,054 matching observations' if real else '1 matching observation',exact=True)).to_be_visible()
            capture('historical-supply',samples)
            first = samples.locator('tbody tr').first.locator('a')
            expected_id = parse_qs(first.get_attribute('href').partition('?')[2])['record'][0]
            first.click()
            panel = page.locator('#water-measurement')
            expect(panel).to_contain_text(expected_id)
            expect(panel).to_contain_text('Archive captured (UTC)')
            expect(panel).to_contain_text('2026-12-15T12:14:09.294172+00:00')
            expect(panel).to_contain_text('NYC publisher edition')
            if not utm:
                exact = finance.download(page,'Export exact measurement CSV')
                require(len(exact)==1 and exact[0]['row']==expected_id and
                        exact[0]['sampledatetime'].startswith('2025-10-') and
                        exact[0]['collection_month']=='2025-10' and exact[0]['publisher_edition']=='2026-11-09' and
                        exact[0]['archive_captured_utc']=='2026-12-15T12:14:09.294172+00:00',
                        'exact historical observation and provenance')
                bookmark = exact[0]['record_url']
                bookmark_bits = urlsplit(bookmark)
                quoted = parse_qs(bookmark_bits.fragment.partition('?')[2])
                origin = urlsplit(page.url)
                require((bookmark_bits.scheme,bookmark_bits.netloc,bookmark_bits.path)==(origin.scheme,origin.netloc,origin.path)
                        and quoted['month']==['2025-10'] and quoted['record']==[expected_id] and
                        quoted['pack']==[exact[0]['evidence_sha256']] and quoted['context']==['building-water'] and
                        bookmark_bits.fragment.startswith('commercial?') and not bookmark_bits.query,
                        'reopenable exact archive CSV URL')
                page.goto(bookmark,wait_until='domcontentloaded')
                expect(panel).to_contain_text(expected_id)
            find('link','Return to water results').click()
            expect(page.locator('select[name=month]')).to_have_value('2025-10')
            find('link','Outbreak reports').click()
            reports = find('region','Outbreak report totals')
            expect(reports.locator('tbody tr')).to_have_count(53 if real else 1)
            capture('outbreaks',reports)
            if not utm:
                export = finance.download(page,'Export outbreak summary CSV')
                require(len(export)==(53 if real else 1) and all('do not endorse' in r['disclaimer'] for r in export)
                        and [sum(int(r[k]) for r in export) for k in ('Waterborne reports','Listing Legionella',
                             'Listing Legionella in care settings')] == ([3106,937,374] if real else [4,2,1]), 'CDC annual export')
            for basis, size in [('area',58),('classification',3)]:
                page.locator('select[name=basis]').select_option(basis)
                find('button','Show reports').click()
                expect(reports.locator('tbody tr')).to_have_count(size if real else 1)
            page.reload(wait_until='domcontentloaded')
            expect(reports.locator('tbody tr')).to_have_count(3 if real else 1)
        find('link','Legionnaires’ disease rates').click()
        rates = find('region','Annual reported incidence')
        expect(rates.locator('tbody tr')).to_have_count(26)
        page.locator('select[name=area]').select_option('NEW YORK CITY')
        find('button','Show annual rates').click()
        expect(rates.locator('tbody tr')).to_have_count(12)
        expect(rates.get_by_text('Provisional',exact=True)).to_have_count(2)
        capture('rates',rates)
        if not utm:
            issued = finance.download(page,'Export annual rates CSV')
            expected = [r for r in data['incidence']['series']['jurisdictions']['rows'] if r[0]=='NEW YORK CITY']
            require(len(issued)==12 and sorted((int(r['year']),r['rate']) for r in issued)==
                    sorted((r[1],r[2]) for r in expected),'CDC area and values')
            visit(q='zz-no-city-site-987654')
            expect(page.get_by_text('No site matched this search.',exact=False)).to_be_visible()
        if pin==gate.DIGEST:
            for state,ccn,ordinal,phrase,event,day,ordinals in [
                    ('NY','330204',174322,'is on or after','B67311','2026-05-14',[174321,174322]),
                    ('NY','330019',169831,'predates','9YYV11','2022-02-22',[169829,169830,169831]),
                    ('NY','330011',169631,None,'26HT11','2026-08-11',[169630,169631]),
                    ('TX','453048',246328,None,'4X5Z11','2025-11-05',[246325,246326,246327,246328])]:
                page.goto(base+'product/'+utm+'#hospital-finding?'+urlencode(dict(
                          state=state,ccn=ccn,ordinal=ordinal)),wait_until='domcontentloaded')
                record = page.locator('#hospital-finding-record')
                expect(record).to_contain_text(str(ordinal))
                guidance = page.locator('#hospital-water-guidance')
                if phrase:
                    expect(guidance).to_contain_text(phrase)
                    expect(guidance).to_contain_text('A0750 alone does not establish')
                    capture('guidance-'+ccn,guidance)
                    if ordinal==174322:
                        page.reload(wait_until='domcontentloaded')
                        expect(guidance).to_contain_text(phrase)
                else:
                    expect(guidance).to_have_count(0)
                if width in (390,1440) or not utm:
                    survey = finance.download(page,'Export exact survey-key records')
                    require([int(r['source_ordinal']) for r in survey]==ordinals and all(
                        r['survey_date']==day and r['survey_event_id']==event for r in survey),
                        'exact survey-key export drift')
        if width in (390,1440):
            # This case uses only the public hospital directory, including in PR fixtures.
            heading=page.locator('#woodhull-historical-procurement')
            def open_dossier(ccn):
                page.goto(base+'product/'+utm+'#facility?'+urlencode(dict(
                    source='hospital',state='NY',ccn=ccn)),wait_until='domcontentloaded')
                page.locator('main[data-ready=facility]').wait_for()
            open_dossier('330396')
            expect(heading).to_contain_text('August 27, 2026')
            expect(heading).to_contain_text('October 15, 2026')
            expect(heading).to_contain_text('No award or installation verified')
            expect(heading.get_by_role('link',name='Official early-work notice',exact=True)).to_have_attribute(
                'href','https://a856-cityrecord.nyc.gov/RequestDetail/20260618001')
            expect(heading.get_by_role('link',name='Separate main construction notice',exact=True)).to_have_attribute(
                'href','https://a856-cityrecord.nyc.gov/RequestDetail/20260624027')
            capture('woodhull-historical-notice',heading)
            page.reload(wait_until='domcontentloaded')
            expect(heading).to_contain_text('Historical solicitation, not an open opportunity')
            open_dossier('330204')
            expect(heading).to_have_count(0)
        require(not errors,'runtime errors')
    finally:
        ctx.close()


def verify_changed_records(browser, base, width, previous, current, out):
    from collections import Counter
    ctx = browser.new_context(viewport={"width":width,"height":960}, accept_downloads=True)
    page = ctx.new_page()
    try:
        for sid in gate.refresh.TARGETS:
            prior = Counter((key,tuple(row[1:])) for key,group in previous["properties"].items()
                            for row in group.get(sid,[]))
            added = []
            for pair, group in current["properties"].items():
                for row in group.get(sid,[]):
                    identity = (pair,tuple(row[1:]))
                    if prior[identity]:
                        prior[identity] -= 1
                    else:
                        added.append((pair,row))
            proof = gate.policy()["summary"]["changes"][sid]
            require(len(added)==proof["currently_only"] and sum(prior.values())==proof["previously_only"],
                    "change census")
            if not added:
                continue
            pair,row = added[0]
            site = next(s for s in current["sites"] if s[-2]==pair)
            params = dict(context="building-water",site=site[0],family=sid,record=row[0],pack=gate.DIGEST)
            page.goto(base+"product/#commercial?"+urlencode(params))
            card = page.locator("#water-exact-record")
            expect(card).to_contain_text(row[0], timeout=45000)
            card.scroll_into_view_if_needed()
            page.screenshot(path=out/f"{width}-water-updated-{sid}.png")
            item, = finance.download(page,"Export exact city record CSV")
            require(item["evidence_sha256"]==gate.DIGEST and item["building_lot"]==pair and
                    item["source_updated_utc"]==current["sources"][sid]["rows_updated_utc"] and
                    all(item[field]==(value or "") for field,value in zip(current["columns"][sid],row,strict=True)),
                    "updated source export")
            if sid=="FS-094":
                page.goto(base+"product/#commercial?"+urlencode(dict(context="building-water",site=site[0])))
                page.get_by_role("button",name="Review building changes",exact=True).click()
                export=page.get_by_role("button",name="Export building changes CSV",exact=True)
                expect(export).to_be_visible(timeout=45000)
                export.evaluate("e=>e.scrollIntoView({block:'center'})")
                require(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),"building changes width")
                page.screenshot(path=out/f"{width}-water-changes.png")
                entries=finance.download(page,"Export building changes CSV")
                expected=Counter()
                for family in gate.refresh.TARGETS:
                    old,new=(Counter(tuple(r[1:]) for r in edition["properties"][pair].get(family,[]))
                             for edition in (previous,current))
                    for pin,changes in ((gate.original.DIGEST,old-new),(gate.DIGEST,new-old)):
                        for vals,count in changes.items():
                            expected[(pin,family,vals)]+=count
                require(len(entries)==expected.total() and entries,"building change total")
                for entry in entries:
                    pin,family=entry["evidence_sha256"],entry["family"]
                    edition={gate.original.DIGEST:previous,gate.DIGEST:current}[pin]
                    record,=(r for r in edition["properties"][pair][family] if r[0]==entry["row"])
                    ref=parse_qs(urlsplit(entry["record_url"]).fragment.partition("?")[2])
                    require(entry["building_lot"]==pair and entry["site"]==site[0] and
                            entry["edition"]==("Current only" if pin==gate.DIGEST else "December 14 only") and
                            json.loads(entry["reported_fields"])==dict(zip(edition["columns"][family],record,strict=True)) and
                            ref==dict(context=["building-water"],family=[family],site=[site[0]],pack=[pin],record=[record[0]]),
                            "exact edition comparison")
                    expected[(pin,family,tuple(record[1:]))]-=1
                require(not any(expected.values()),"change multiset")
    finally:
        ctx.close()


def verify_catalog_return(browser, base, width, query, out):
    ctx = browser.new_context(viewport={"width":width,"height":900},service_workers="block")
    try:
        page = ctx.new_page()
        page.goto(base+"product/"+query+"#hospital-catalog-quality?kind=catalog-ipf-facility&state=NC")
        search = page.locator("input[name=catalog_q]")
        order = page.locator("select[name=catalog_sort]")
        search.fill("MEMORIAL MISSION")
        order.select_option("field:1")
        page.get_by_role("button",name="Apply ASC/IPF filters",exact=True).click()
        row = page.locator("#catalog-research-results tbody tr").filter(has_text="940").first
        link = row.locator("a").first
        expect(link).to_be_visible()
        origin = "#"+urlsplit(page.url).fragment
        require("MEMORIAL+MISSION" in origin and "field%3A1" in origin and
                "ccn=340002" in link.get_attribute("href"),"applied psychiatric catalog search")
        link.click()
        back = page.get_by_role("link",name="Back to research",exact=True).first
        expect(back).to_have_attribute("href",origin)
        back.click()
        expect(search).to_have_value("MEMORIAL MISSION")
        expect(order).to_have_value("field:1")
        expect(link).to_be_visible()
        page.reload()
        expect(link).to_be_visible()
        row.scroll_into_view_if_needed()
        require(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),"catalog width")
        page.screenshot(path=out/f"{width}-ipf-return-{'utm' if query else 'ordinary'}.png")
    finally:
        ctx.close()


def check_archive(browser,base,width,previous,out):
    context=browser.new_context(viewport={"width":width,"height":960},accept_downloads=True)
    try:
        page=context.new_page()
        for sid in gate.refresh.TARGETS:
            site=next(s for s in previous["sites"] if previous["properties"].get(s[-2],{}).get(sid))
            row=previous["properties"][site[-2]][sid][0]
            params=dict(context="building-water",site=site[0],family=sid,record=row[0],pack=gate.original.DIGEST)
            page.goto(base+"product/#commercial?"+urlencode(params))
            card=page.locator("#water-exact-record")
            expect(card).to_contain_text(row[0],timeout=45000)
            expect(page.get_by_text("This link opens the December 14 archive.",exact=False)).to_be_visible()
            item,=finance.download(page,"Export exact city record CSV")
            require(item["evidence_sha256"]==gate.original.DIGEST and item["building_lot"]==site[-2]
                    and all(item[col]==(v or "") for col,v in zip(previous["columns"][sid],row,strict=True)),
                    "prior exported link was retargeted")
            if sid=="FS-094":
                card.scroll_into_view_if_needed()
                page.screenshot(path=out/f"{width}-water-archived-tower.png")
            if sid=="FS-192":
                params.pop("site")
                params.pop("family")
                page.goto(base+"product/#commercial?"+urlencode(dict(params,view="permits")))
                expect(page.locator("#city-permit")).to_contain_text(row[0],timeout=45000)
                permit,=finance.download(page,"Export exact permit CSV")
                require(permit["evidence_sha256"]==gate.original.DIGEST and permit["row"]==row[0],"prior permit edition")
    finally:
        context.close()


def main():
    parser = ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--runtime',type=Path)
    mode.add_argument('--live',action='store_true')
    mode.add_argument('--fixture',action='store_true')
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    with TemporaryDirectory() as d:
        if args.fixture:
            args.runtime = Path(d)
            data,pin = fixture(args.runtime)
        else:
            require(not args.runtime or not args.out.resolve().is_relative_to(args.runtime.resolve()),'separate browser proof')
        with finance.site(args.runtime) as base:
            if not args.fixture:
                previous = gate.original.validate(prior.read(base,gate.original.PATH,gate.original.DIGEST,gate.original.FILE["bytes"]))
                pin = gate.DIGEST
                data = gate.validate(prior.read(base,gate.PATH,pin,gate.FILE['bytes']))
            with sync_playwright() as engine,engine.chromium.launch(headless=True) as browser:
                widths = (390,1440) if args.fixture else finance.WIDTHS
                for width in widths:
                    if not args.fixture:
                        check_archive(browser,base,width,previous,args.out)
                        verify_changed_records(browser,base,width,previous,data,args.out)
                    for utm in ('','?utm_source=chatgpt.com'):
                        verify_browser(browser,base,width,utm,data,pin,args.out)
                        if not args.fixture:
                            verify_catalog_return(browser,base,width,utm,args.out)
                if not args.live:
                    page = browser.new_page()
                    page.route('**/nyc-property-refresh/evidence.json*',lambda route:route.fulfill(status=200,body='{}'))
                    page.goto(base+'product/#commercial?context=building-water')
                    expect(page.get_by_text('Water evidence unavailable',exact=True)).to_be_visible(timeout=30000)
                    require(not page.locator('#water-sites').count(),'partial results')
                    page.close()
            (args.out/'water-review.json').write_text(json.dumps(dict(status='PASS',mode='live' if args.live else
                'fixture' if args.fixture else 'prepared',widths=widths,ordinary_utm_warm=True,
                water_sha256=pin,summary=data['summary'],corruption_tested=not args.live),sort_keys=True))


if __name__=='__main__':
    main()
