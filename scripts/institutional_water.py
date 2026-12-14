"""Source-preserving private water and property admission. No network during replay."""
from collections import defaultdict
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import re
import zipfile

from build_combined import require
from scripts import cdc_legionnaires as cdc
from scripts import nyc_building_water as city
from scripts import nyc_water_profile as soql
from scripts.regulatory_blob_delivery import decode

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / 'research/nyc_institutional_water_scope_20261214.json'
PIN = '40c38556a4e2b07daa450d9bb9c8f857befcf482b6b2d0503581186eb3fe0c72'
ORDER = ('FS-182','FS-094','FS-095','FS-183','FS-185','FS-186','FS-184','FS-187')
PAGE = 25000
LIMIT = 24_000_000
MAX_ROWS = {'FS-182': 5000, 'FS-094':10000, 'FS-095':170000, 'FS-183':55000,
            'FS-185':95000, 'FS-186':160000, 'FS-184':40000}
DIRECTORIES = ('hospital','nursing','home-health','hospice','dialysis','rehabilitation','long-term-hospital')


def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',',':'))+'\n').encode()


def scope():
    raw = SCOPE.read_bytes()
    require(city.digest(raw) == PIN, 'private source authority')
    policy = decode(raw)
    require(policy['public_serving'] is False and set(policy['datasets']) == set(city.SOURCES), 'scope')
    return policy['datasets']


def metadata(source, view, expected):
    require(set(view) == {'name','attribution','description','licenseId','license','publicationDate',
                           'rowsUpdatedAt','viewLastModified','source','dataset','fields','metadata_sha256',
                           'publisher_notes','attachments'}, 'metadata allowlist')
    for k, value in view.items():
        if k in ('rowsUpdatedAt','viewLastModified','metadata_sha256'):
            continue
        if k == 'fields':
            original = [{k:v for k,v in c.items() if k != 'use'} for c in expected[k]]
            require(value == original, 'field contract')
        else:
            require(value == expected[k], 'publisher scope or terms changed')
    require(source == view['source'] and view['dataset'] == city.SOURCES[source]
            and view['rowsUpdatedAt'] >= expected['rowsUpdatedAt']
            and re.fullmatch('[0-9a-f]{64}',view['metadata_sha256']), 'publisher identity')


def count_path(source):
    params = {'$select':'count(*) as observations'}
    if source in soql.FILTERS:
        params['$where'] = soql.FILTERS[source]
    return soql.path(source,params)


def count(source):
    raw = city.download(count_path(source),2048)
    line, = decode(raw)
    n = int(line['observations'])
    require(0 < n <= MAX_ROWS[source], 'bounded observation count')
    return n


def check_rows(source, raw, selected, expected, seen):
    rows = decode(raw)
    require(isinstance(rows, list) and len(rows)==expected, 'page count')
    allowed = {'source_row',*selected}
    for row in rows:
        require(isinstance(row,dict) and set(row)<=allowed and
                all(isinstance(v,str) and len(v)<=20000 for v in row.values()), 'field allowlist')
        uid = row.get('source_row','')
        require(re.fullmatch(r'[a-zA-Z0-9_.~-]{5,90}',uid) and uid not in seen,'source row collision')
        seen.add(uid)
        if source == 'FS-182':
            require(row['facgroup']=='HEALTH CARE', 'care filter')
        if source == 'FS-184':
            require(row['sampledatetime'].startswith('2026-09-'), 'closed distribution window')
    return rows


def collect(source, policy):
    started = datetime.now(timezone.utc).isoformat()
    if source == 'FS-187':
        parts = cdc.fetch()
        cdc.projection(parts)
        return {'source':source,'started':started,'finished':datetime.now(timezone.utc).isoformat()}, parts
    expected = policy[source]
    view = city.describe(source)
    metadata(source,view,expected)
    total = count(source)
    pages, parts, seen = [], {}, set()
    for offset in range(0,total,PAGE):
        path = soql.query(source, expected['selected'], offset, PAGE)
        raw = city.download(path,LIMIT)
        n = min(total-offset,PAGE)
        check_rows(source,raw,expected['selected'],n,seen)
        name = str(offset)+'.json'
        pages.append(dict(name=name, url=city.ORIGIN+path, rows=n, bytes=len(raw), sha256=city.digest(raw)))
        parts[name] = raw
    end = city.describe(source)
    require(count(source)==total==len(seen) and
            {k:v for k,v in view.items() if k!='metadata_sha256'} ==
            {k:v for k,v in end.items() if k!='metadata_sha256'}, 'edition changed during collection')
    return dict(source=source, started=started, finished=datetime.now(timezone.utc).isoformat(),
                metadata=view, end_metadata_sha256=end['metadata_sha256'], rows=total,
                count_url=city.ORIGIN+count_path(source), pages=pages), parts


def build_archive(included=ORDER):
    stream = io.BytesIO()
    catalog = {}
    failures = []
    require(included and set(included)<=set(ORDER) and len(included)==len(set(included)), 'source scope')
    policy = scope()
    with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as out:
        for source in included:
            try:
                info,parts = collect(source,policy)
            except Exception as exc:
                import traceback
                lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename==__file__]
                print('HELD', source, type(exc).__name__, getattr(exc,'code',None),lines, flush=True)
                failures.append(source)
                continue
            catalog[source] = info
            for key,data in parts.items():
                out.writestr(source+'/'+key, data)
            print('ACQUIRED', source, info.get('rows',650), flush=True)
        require(catalog, 'no qualified sources')
        out.writestr('catalog.json',encode({'policy':PIN,'sources':catalog,'held':failures}))
    return stream.getvalue()


def scan(archive,source,info,policy,names):
    require(info['source']==source and datetime.fromisoformat(info['started']) <=
            datetime.fromisoformat(info['finished']), 'source times')
    if source == 'FS-187':
        names.update(source+'/'+key for key in cdc.CHARTS)
        return cdc.projection({key:archive.read(source+'/'+key) for key in cdc.CHARTS})
    expected = policy[source]
    metadata(source,info['metadata'],expected)
    n = info['rows']
    require(0<n<=MAX_ROWS[source] and info['count_url']==city.ORIGIN+count_path(source)
            and re.fullmatch('[a-f0-9]{64}',info['end_metadata_sha256']), 'publisher count scope')
    rows, seen = [], set()
    for offset,page in zip(range(0,n,PAGE),info['pages'],strict=True):
        name = str(offset)+'.json'
        member = source+'/'+name
        names.add(member)
        raw = archive.read(member)
        expected_count = min(n-offset,PAGE)
        require(page == dict(name=name, url=city.ORIGIN+soql.query(source,expected['selected'],offset,PAGE),
                             rows=expected_count, bytes=len(raw), sha256=city.digest(raw)), 'source page provenance')
        rows.extend(check_rows(source,raw,expected['selected'],expected_count,seen))
    require(len(seen)==len(rows)==n, 'distinct publisher observations')
    return rows


def digits(value, width):
    text = re.sub(r'\.0+$','',value or '')
    if not re.fullmatch('[1-5][0-9]{'+str(width-1)+'}',text) or not int(text[1:]):
        return ''
    return text


def property_key(row, source):
    building = digits(row.get('bin'),7)
    lot = digits(row.get('bbl'),10)
    if source=='FS-185' and building:
        borough = {'BRONX':'2','BROOKLYN':'3','MANHATTAN':'1','QUEENS':'4','STATEN ISLAND':'5'}.get(
            row.get('borough','').strip().upper())
        block, parcel = row.get('block',''),row.get('lot','')
        if borough and re.fullmatch('[0-9]{1,5}',block) and re.fullmatch('[0-9]{1,4}',parcel):
            lot = borough+block.zfill(5)+parcel.zfill(4)
    if not building or not lot or building[0]!=lot[0] or int(lot[1:6])==0 or int(lot[6:])==0:
        return ''
    return building+'/'+lot


def address(record, postcode):
    street = ' '.join((record or '').upper().split())
    if (not re.fullmatch(r'[0-9][A-Z0-9 .#/-]*[A-Z][A-Z0-9 .#/-]*',street)
            or not re.fullmatch('[0-9]{5}',postcode or '') or postcode=='00000'
            or re.search(r'\b(?:P\.?\s*O\.?|POST OFFICE)\s*BOX\b',street)):
        return None
    return street, postcode


def directory():
    rows = defaultdict(list)
    digests = {}
    for family in DIRECTORIES:
        raw = (ROOT/'web/public-directory'/(family+'.json')).read_bytes()
        digests[family] = city.digest(raw)
        data = decode(raw)
        require(data['source']==family and data['row_count']==len(data['records']), 'directory scope')
        for r in data['records']:
            key = address(r.get('address'), r.get('zip'))
            if key and r['state']=='NY':
                rows[key].append([family,r['ccn'],data['release']])
    return rows,digests


def reconcile(raw):
    """Derive retained relationships from source bytes again, including on readback."""
    require(0<len(raw)<=65_000_000,'edition size')
    policy = scope()
    addresses, pins = directory()
    sites, properties, distribution = [], {}, []
    rates = None
    counts, provenance = {}, {}
    with zipfile.ZipFile(io.BytesIO(raw),'r') as archive:
        files = archive.infolist()
        require(len(files)==len(set(archive.namelist()))<=40 and
                all(0<x.file_size<=LIMIT and x.compress_type==zipfile.ZIP_DEFLATED for x in files)
                and sum(x.file_size for x in files)<=350_000_000, 'archive bounds')
        control = decode(archive.read('catalog.json'))
        included = control['sources']
        held = control['held']
        require(control['policy']==PIN and included and not set(held)&set(included)
                and set(included)|set(held)==set(ORDER) and len(held)==len(set(held)), 'source partition')
        names = {'catalog.json'}
        for source in ORDER:
            if source not in included:
                continue
            info = included[source]
            rows = scan(archive,source,info,policy,names)
            provenance[source] = dict(started=info['started'],finished=info['finished'])
            if source=='FS-187':
                rates = rows
                counts[source] = {k:len(v['rows']) for k,v in rows['series'].items()}
                continue
            provenance[source].update(dataset=city.SOURCES[source],url=policy[source]['url'],
                                      rows_updated_utc=datetime.fromtimestamp(info['metadata']['rowsUpdatedAt'],
                                                                             timezone.utc).isoformat(),
                                      pages=[p['sha256'] for p in info['pages']])
            tally = counts[source] = dict(source_rows=len(rows))
            if source=='FS-184':
                tally.update(distinct_samples=len({r['sampleid'] for r in rows if r.get('sampleid')}),
                             results_reported=sum(bool(r.get('final')) for r in rows))
                distribution = rows
                continue
            if source in ('FS-094','FS-095'):
                tally['distinct_systems'] = len({r['system_id'] for r in rows if r.get('system_id')})
            if source=='FS-094':
                tally['rows_with_reported_dates'] = sum(bool(r.get('sampledates')) for r in rows)
            if source in ('FS-095','FS-183'):
                tally['coded_rows'] = sum(bool(r.get('violation_code')) for r in rows)
            valid = 0
            attached = []
            for row in rows:
                key = property_key(row,source)
                valid += bool(key)
                if source=='FS-182':
                    candidates = addresses.get(address(row.get('address'),row.get('zipcode')),[])
                    sites.append(dict(site=row,property_key=key,address_candidates=candidates))
                    if key:
                        group = properties.setdefault(key,dict(facilities=[],records={}))
                        group['facilities'].append(row['source_row'])
                elif key in properties:
                    properties[key]['records'].setdefault(source,[]).append(row)
                    attached.append(row)
            tally['building_and_lot_rows'] = valid
            if source=='FS-182':
                tally.update(unique_building_lots=len(properties),sites_with_address_candidates=sum(
                    bool(r['address_candidates']) for r in sites), sites_with_operator=sum(
                    bool(r.get('opname')) for r in rows))
            else:
                tally.update(at_same_building_lot=len(attached),
                             distinct_matched_properties=len({property_key(r,source) for r in attached}))
                if source in ('FS-095','FS-183'):
                    tally['matched_coded_rows'] = sum(bool(r.get('violation_code')) for r in attached)
                if source=='FS-094':
                    tally['matched_systems'] = len({r['system_id'] for r in attached if r.get('system_id')})
                    tally['matched_rows_with_dates'] = sum(bool(r.get('sampledates')) for r in attached)
        require(set(archive.namelist())==names,'unapproved archive member')
    matched = 0
    for group in properties.values():
        records = group['records']
        systems = {r['system_id'] for r in records.get('FS-094',[]) if r.get('system_id')}
        for row in records.get('FS-095',[]):
            if row.get('system_id') in systems:
                matched += 1
    summary = dict(counts=counts,held=held,properties_with_records=sum(bool(g['records']) for g in properties.values()),
                   tower_results_with_same_property_and_registered_system=matched,
                   public_serving=False,public_rows=0)
    payload = encode(dict(contract=PIN,source_zip=city.digest(raw),directories=pins,provenance=provenance,
                          care_sites=sites,properties=properties,distribution=distribution,
                          incidence=rates,summary=summary))
    require(len(payload)<32_000_000,'linked payload bound')
    return payload,summary
