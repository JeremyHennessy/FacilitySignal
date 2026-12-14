"""Resolve city equipment and energy records only at verified building and lot keys."""
from collections import Counter,defaultdict
from contextlib import closing
from datetime import datetime,timezone
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

from build_combined import require
from scripts import institutional_water as w
from scripts import water_projection as prior
from scripts import nyc_property_history as nyc

ROOT = w.ROOT
POLICY = ROOT/'research/nyc_property_evidence_20261214.json'
PIN = '5b8bcfd883fb188a27580f8230e9544c36b12a3f358b298c31bd36a9b6f44d1a'
PAGE = 2500
LIMIT = 12000000
STEP = 65
SOURCE = 'nyc-medical-building-projections.zip'
LINKED = 'nyc-medical-building-history.json'
city, encode, decode = w.city,w.encode,w.decode


def scope():
    raw = POLICY.read_bytes()
    require(city.digest(raw)==PIN,'reviewed property policy')
    doc = decode(raw)
    require(not doc['public_serving'] and doc['site_policy']==w.PIN and set(doc['datasets'])==set(nyc.SOURCES)
            and all(d['dataset']==nyc.SOURCES[k] and d['selected']==nyc.FIELDS[k].split()
                    for k,d in doc['datasets'].items()),'approved property scope')
    return doc


def cohort(env):
    policy = scope()
    with closing(prior.Reader(env)) as store:
        data = prior.read(store,policy['source_sha256'],policy['receipt_sha256'])
    raw, _ = prior.evaluate(data)
    require(city.digest(raw)==policy['site_projection'],'cohort edition')
    keys = sorted(decode(raw)['properties'])
    require(keys and all(w.property_key(dict(zip(('bin','bbl'),k.split('/'))),'FS-182')==k for k in keys),
            'qualified building and lot')
    return encode(keys)


def groups(source, keys):
    values = sorted({key.split('/')[int(source=='FS-189')] for key in keys})
    for i in range(0,len(values),STEP):
        yield values[i:i+STEP]


def verify_view(source,view,definition):
    require(view['source']==source and view['dataset']==nyc.SOURCES[source]
            and view['rowsUpdatedAt']>=definition['reviewed_at'],'publisher identity and edition')
    require(all(definition['agency'][k]==view[k] for k in definition['agency']),'publisher use changes')
    require([f for f in view['fields'] if f['fieldName'] in definition['selected']]==definition['fields'],
            'published field meanings')


def key_value(value):
    return re.sub(r'\.0+$','',value or '')


def check(source,raw,group,seen):
    rows = decode(raw)
    fields = set(nyc.FIELDS[source].split())|{'source_row'}
    require(isinstance(rows,list) and len(rows)<=PAGE,'page bound')
    for row in rows:
        uid = row['source_row']
        require(set(row)<=fields and all(type(v) is str and len(v)<=2000 for v in row.values())
                and key_value(row[nyc.KEY[source]]) in group and re.fullmatch('[a-zA-Z0-9_.~-]{1,90}',uid)
                and uid not in seen,'publisher row key, boundary or identity')
        seen.add(uid)
    return rows


def collect(source,keys,definition):
    info = nyc.describe(source)
    verify_view(source,info,definition)
    parts, pages, seen = {}, [], set()
    for i,group in enumerate(groups(source,keys)):
        for offset in range(0,30000,PAGE):
            path = nyc.query(source,group,offset,PAGE)
            raw = city.download(path,LIMIT)
            rows = check(source,raw,group,seen)
            name = f'{source}/{i}-{offset}.json'
            parts[name] = raw
            pages.append(dict(name=name,sha256=city.digest(raw),rows=len(rows),url=city.ORIGIN+path))
            if len(rows)<PAGE:
                break
        else:
            raise ValueError('source pagination cap')
    after = nyc.describe(source)
    require(seen and all(info[k]==after[k] for k in info if k!='metadata_sha256'),'empty or shifting edition')
    return parts,dict(view=info,finished=datetime.now(timezone.utc).isoformat(),pages=pages,
                      rows=len(seen),end_sha256=after['metadata_sha256'])


def build_archive(cohort_bytes):
    policy = scope()
    keys = decode(cohort_bytes)
    require(keys and all(w.property_key(dict(zip(('bin','bbl'),k.split('/'))),'FS-182')==k for k in keys),'site keys')
    buf = io.BytesIO()
    catalog,held = {},[]
    with ZipFile(buf,'w',compression=ZIP_DEFLATED) as out:
        for source in nyc.SOURCES:
            try:
                parts,info = collect(source,keys,policy['datasets'][source])
            except Exception as exc:
                import traceback
                line = [t.lineno for t in traceback.extract_tb(exc.__traceback__) if t.filename==__file__]
                print('HELD',source,type(exc).__name__,getattr(exc,'code',None),line,flush=True)
                held.append(source)
                continue
            catalog[source] = info
            print('ACQUIRED',source,info['rows'],flush=True)
            for name,part in parts.items():
                out.writestr(name,part)
        require(catalog,'no usable city records')
        out.writestr('cohort.json',cohort_bytes)
        out.writestr('manifest.json',encode(dict(policy=PIN,sources=catalog,held=held)))
    return buf.getvalue()


def scan(archive,keys,source,info,definition,names):
    verify_view(source,info['view'],definition)
    require(datetime.fromisoformat(info['finished']).tzinfo and re.fullmatch('[0-9a-f]{64}',info['end_sha256']),
            'publisher read provenance')
    seen,rows = set(),[]
    pages = iter(info['pages'])
    for i,group in enumerate(groups(source,keys)):
        for offset in range(0,30000,PAGE):
            name = f'{source}/{i}-{offset}.json'
            part = archive.read(name)
            batch = check(source,part,group,seen)
            names.add(name)
            require(next(pages)==dict(name=name,sha256=city.digest(part),rows=len(batch),
                    url=city.ORIGIN+nyc.query(source,group,offset,PAGE)), 'city page identity')
            rows.extend(batch)
            if len(batch)<PAGE:
                break
        else:
            raise ValueError('source pagination cap')
    require(next(pages,None) is None and len(rows)==info['rows'] and rows,'city pagination')
    return rows


def index(records,field):
    grouped = defaultdict(list)
    for row in records:
        grouped[key_value(row.get(field))].append(row)
    return grouped


def connect(keys,records):
    buildings = index(records.get('FS-188',[]),'bin')
    lots = index(records.get('FS-189',[]),'bbl')
    # A site address or a CMS provider number cannot repair a missing or conflicting identifier.
    anchors, parcels = {},{}
    buildings_by_lot = defaultdict(list)
    reasons = Counter()
    census = Counter(k.split('/')[0] for k in keys)
    for key in keys:
        number,lot = key.split('/')
        if census[number]!=1 or len(buildings[number])!=1:
            reasons['unresolved_building'] += 1
            continue
        shape, = buildings[number]
        if key_value(shape.get('base_bbl'))!=lot:
            reasons['different_or_missing_lot'] += 1
            continue
        if len(lots[lot])!=1:
            reasons['unresolved_lot'] += 1
            continue
        parcel, = lots[lot]
        components = [key_value(parcel.get(k)) for k in ('borocode','block','lot')]
        if not all(s.isdigit() for s in components) or [int(s) for s in components]!=[
                int(lot[0]),int(lot[1:6]),int(lot[6:])]:
            reasons['inconsistent_lot'] += 1
            continue
        anchors[key] = dict(footprint=shape['source_row'],parcel=parcel['source_row'])
        parcels[lot] = parcel
        buildings_by_lot[lot].append(number)
    verified = {k.split('/')[0]:k for k in anchors}
    linked = {s:[] for s in records}
    withheld = defaultdict(Counter)
    for source,rows in records.items():
        for row in rows:
            identity = key_value(row[nyc.KEY[source]])
            if source=='FS-189':
                if identity in parcels:
                    linked[source].append([identity,row])
                else:
                    withheld[source]['unconfirmed_parcel'] += 1
                continue
            key = verified.get(identity)
            if not key:
                withheld[source]['unconfirmed_building'] += 1
                continue
            lot = key.split('/')[1]
            if source in ('FS-190','FS-192','FS-193'):
                column = {'FS-190':'nyc_borough_block_and_lot','FS-192':'bbl','FS-193':'gis_bbl'}[source]
                if key_value(row.get(column))!=lot:
                    withheld[source]['other_compound_or_missing_lot'] += 1
                    continue
                if source=='FS-190' and (key_value(row.get('number_of_buildings'))!='1' or
                        not re.fullmatch(r'20[0-9]{2}',row.get('report_year',''))):
                    withheld[source]['multiple_unknown_buildings_or_year'] += 1
                    continue
            linked[source].append([key,row])
        require(len(linked[source])+sum(withheld[source].values())==len(rows),'source partition')
    require(len(anchors)+sum(reasons.values())==len(keys),'identity partition')
    summary = dict(qualified_building_lots=len(anchors),unique_tax_lots=len(parcels),
                   multiple_eligible_buildings_on_lot=sum(len(x)>1 for x in buildings_by_lot.values()),
                   candidate_pairs=len(keys),unresolved=dict(reasons),source_rows={s:len(r) for s,r in records.items()},
                   matched_rows={s:len(r) for s,r in linked.items()},withheld=dict(withheld),
                   covered_keys={s:len({pair for pair,_ in batch}) for s,batch in linked.items()},
                   reported_fields={s:{f:sum(bool((r.get(f) or '').strip()) for _,r in v)
                        for f in nyc.FIELDS[s].split()} for s,v in linked.items()},
                   benchmark_years=dict(Counter(x['report_year'] for _,x in linked.get('FS-190',[]))),
                   cms_relationships_confirmed=0, ownership_confirmed=0, public_serving=False,public_rows=0)
    return dict(anchors=anchors,records=linked),summary


def reconcile(raw,expected):
    policy = scope()
    require(0<len(raw)<=65_000_000,'publication bounds')
    records = {}
    with ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        require(len(entries)==len(set(archive.namelist()))<=512 and
                all(0<p.file_size<=LIMIT and p.compress_type==ZIP_DEFLATED for p in entries) and
                sum(p.file_size for p in entries)<=200_000_000,'bounded sources')
        require(archive.read('cohort.json')==expected,'retained cohort')
        keys = decode(expected)
        m = decode(archive.read('manifest.json'))
        held, included = m['held'],m['sources']
        require(m['policy']==PIN and included and not set(held)&set(included) and len(held)==len(set(held))
                and set(held)|set(included)==set(nyc.SOURCES),'reviewed publisher scope')
        names = {'manifest.json','cohort.json'}
        for s,d in included.items():
            records[s] = scan(archive,keys,s,d,policy['datasets'][s],names)
        require(names==set(archive.namelist()),'unreviewed member')
    doc,summary = connect(keys,records)
    summary['held'] = held
    linked = encode(dict(doc,policy=PIN,source_sha256=city.digest(raw),parent=policy['site_projection'],
                         summary=summary))
    require(len(linked)<32_000_000,'linked size')
    return linked,summary
