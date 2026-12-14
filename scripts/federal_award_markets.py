"""Reconstruct service and performance markets from two certified FS-060 monthly editions."""
from collections import Counter,defaultdict
from contextlib import closing
from decimal import Decimal,localcontext
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import azure_national_archive as archive
from build_combined import require,sha,readonly
from scripts import archive_usaspending_awards as original
from scripts import audit_azure_archive_inventory as inv
from scripts import azure_source_archive as storage, azure_verified_extension as ext

WORKFLOW='JeremyHennessy/FacilitySignal/.github/workflows/federal-award-markets.yml@refs/heads/main'
PINS={'va':('1521409bf1ee008241b458571cc1f5ad6215811136dda5f32d7a5139d684baa9',4325),
      'hhs':('3dc61afe270d55bd9a7a24c56c82f0aec9c35b6d6fee8f26e69cbc2aa1cf67b5',161)}
NAICS={
 '236220':'Commercial and institutional building construction',
 '238210':'Electrical and wiring installation contractors',
 '238220':'Plumbing, heating and air-conditioning contractors',
 '221310':'Water supply and irrigation systems',
 '221320':'Sewage treatment facilities',
 '541330':'Engineering services',
 '541380':'Testing laboratories and services',
 '561210':'Facilities support services',
 '561720':'Janitorial services',
 '562112':'Hazardous waste collection',
 '562211':'Hazardous waste treatment and disposal',
 '562910':'Remediation services',
 '811210':'Electronic and precision equipment repair and maintenance',
 '811310':'Commercial and industrial machinery repair and maintenance'
}
REGIONS=set('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC GU PR VI AS MP'.split())


class Reader(storage.SourceAzure):
    def create(self,*args,**kwargs):
        raise ValueError('read only')


def markets(rows):
    states,industry,products=Counter(),Counter(),Counter()
    value_states=Counter()
    money=defaultdict(list)
    service=defaultdict(Counter)
    require(len({r[0] for r in rows})==len(rows),'duplicate award')
    for r in rows:
        state,country,code,psc=r[9:13]
        region=state if state in REGIONS and country in ('USA','US') else 'unassigned'
        states[region]+=1
        industry[code or 'unreported']+=1
        products[psc or 'unreported']+=1
        if code in NAICS:
            service[code][region]+=1
        if r[7] is None:
            value_states['missing']+=1
            continue
        amount=Decimal(r[7])
        require(amount.is_finite() and amount.adjusted()<=30 and amount.as_tuple().exponent>=-15,'amount bounds')
        value_states['negative' if amount<0 else 'positive' if amount>0 else 'zero']+=1
        money[code or 'unreported'].append(amount)
    require(sum(states.values())==sum(industry.values())==sum(products.values())==sum(value_states.values())==len(rows),
            'incomplete market partition')
    require(all(sum(counts.values())==industry[code] for code,counts in service.items()),'industry region totals')
    # Keep a single aggregate per industry. Never expose an individual award amount or recipient.
    aggregates={}
    with localcontext() as ctx:
        ctx.prec=80
        for code,n in industry.items():
            values=money[code]
            aggregates[code]=dict(count=n,reported=len(values),
                sum_of_reported_award_amounts_usd=format(sum(values,Decimal('0')),'f') if len(values)>1 else None)
    return dict(rows=len(rows),region_counts=dict(states),industries=aggregates,product_service_codes=dict(products),
                selected_industry_regions=dict(service),amount_states=dict(value_states))


def metadata():
    ledger=json.loads(inv.LEDGER.read_bytes())
    inv.totals(ledger)
    pins={}
    for agency,(pin,n) in PINS.items():
        row,=[r for r in ledger['receipts'] if r['key']==original.KEY and r['source_sha256']==pin]
        require(row['observations']==n and {e['path'] for e in row['files']}=={'audit.json','projection.sqlite3'}
                and len(row['files'])==2,'archive pins')
        pins[agency]=row
    return pins


def restore(store,root):
    national=ext.national_manifest(store)
    output={}
    for agency,pin in metadata().items():
        target=root/agency
        target.mkdir(mode=0o700)
        name=storage.prefix_for(original.KEY,pin['source_sha256'])+'/complete.json'
        receipt,digest,etag=ext.read_small(store,name)
        inv.source_matches(receipt,pin,national)
        evidence=json.loads((inv.ROOT/'research'/('usaspending_'+agency+'_contract_archive_20261130.json')).read_bytes())
        require(receipt==evidence['receipt'] and evidence['independent_restore']['status']=='PASS','source receipt')
        for f in pin['files']:
            ext.fetch_verified(store,receipt['payload_prefix']+'/'+f['path'],f,target/f['path'])
        summary=receipt['summary']
        path=target/'projection.sqlite3'
        require(original.verify(path,agency,summary)==PINS[agency][1],'row parity')
        audit=json.loads((target/'audit.json').read_bytes())
        source=receipt['publisher']
        require(audit['publisher']==source and audit['summary']==summary and audit['projection_sha256']==sha(path)
                and source['identity']['filter']==original.filters(agency,original.MONTH_START,original.MONTH_END)
                and source['identity']['selected_fields']==original.FIELDS
                and source['identity']['projection_sha256']==summary['selected_projection_sha256']
                and not audit['public_promotion'],'edition contract')
        with closing(readonly(path)) as db:
            rows=db.execute('SELECT * FROM awards ORDER BY generated_id').fetchall()
            result=markets(rows)
            require(result['amount_states']==summary['amount_states'],'zeroes and missing amounts')
            require({k:v['count'] for k,v in result['industries'].items()}==
                    dict(db.execute("SELECT coalesce(reported_naics_code,'unreported'),count(*) FROM awards GROUP BY 1")),
                    'independent classification')
            require(result['product_service_codes']==
                    dict(db.execute("SELECT coalesce(reported_psc_code,'unreported'),count(*) FROM awards GROUP BY 1")),
                    'independent product codes')
        require(ext.read_small(store,name,digest)[2]==etag,'receipt changed')
        output[agency]=dict(result,source_sha256=pin['source_sha256'],receipt_sha256=digest,
                            retrieved_at=source['retrieved_at'],projection=summary['selected_projection_sha256'])
    ext.unchanged(store,national)
    return dict(status='PASS',departments=output,public_rows=0,azure_writes=0,publisher_requests=0,source_id='FS-060',
                source=original.AWARDS,from_date=original.MONTH_START,through=original.MONTH_END,selected_codes=NAICS,
                confirmed_facilities=0,open_bids=0,recipient_identifiers=0,
                scope='New federal prime contract awards by base obligation date. Amounts as reported at retrieval. '
                      'These are historical awards. Monthly spending, individual facility orders, current opportunity '
                      'and specific equipment details cannot be determined from these classifications.')


def main(env):
    run,commit=archive.run_key(env)
    require(env['GITHUB_EVENT_NAME']=='push' and env['GITHUB_RUN_ATTEMPT']=='1' and
            env['GITHUB_JOB']=='restore' and env['GITHUB_WORKFLOW_REF']==WORKFLOW,'protected restore only')
    os.umask(0o077)
    runner=Path(env['RUNNER_TEMP']).resolve()
    require(not runner.is_relative_to(inv.ROOT),'outside checkout')
    with closing(Reader(env)) as store, TemporaryDirectory(dir=runner) as temp:
        result=restore(store,Path(temp))
    with (runner/'federal-award-markets.json').open('xb') as f:
        f.write(archive.encode(dict(result,run=run,commit=commit)))


if __name__=='__main__':
    try:
        main(os.environ)
    except Exception as exc:
        import traceback
        print('Archive join held',type(exc).__name__,[(Path(f.filename).name,f.lineno)
              for f in traceback.extract_tb(exc.__traceback__) if 'scripts/' in f.filename])
        raise SystemExit(1) from None
