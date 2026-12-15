"""FS-184. Reconcile the eleven months immediately before the admitted September extract.

Collect only the existing DEP fields. Keep exact response pages alongside a queryable
projection inside the private source database. Never match samples to properties.
"""
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory

from build_combined import require, readonly, check_integrity, sha
from scripts import institutional_water as water
from scripts import nyc_water_profile as soql

ID = 'FS-184'
MONTHS = tuple(f'2025-{m:02d}' for m in range(10,13)) + tuple(f'2026-{m:02d}' for m in range(1,9))
END = '2026-09'
FIELDS = ('source_row','sampledatetime','sampleid','sample_type','analyte','final','units',
          'resultstatus','system','borough')
COUNT = 'count(*) as observations'
SCOPE = ('NYC DEP distribution observations only. The collection window excludes September 2026. '
         'No premise, provider, exposure or compliance attribution. No public serving.')
PAGES = 'SELECT month,offset_rows,body FROM pages ORDER BY month,offset_rows'


def path(month, offset=None):
    require(month in MONTHS, 'unreviewed month')
    end = (*MONTHS,END)[MONTHS.index(month)+1]
    where = f"sampledatetime >= '{month}-01T00:00:00.000' AND sampledatetime < '{end}-01T00:00:00.000'"
    if offset is None:
        return soql.path(ID, {'$select':COUNT,'$where':where})
    require(type(offset) is int and 0<=offset<water.MAX_ROWS[ID] and offset%water.PAGE==0, 'page boundary')
    return soql.path(ID, {'$select':':id as source_row,'+','.join(FIELDS[1:]),'$order':':id',
                          '$limit':str(water.PAGE),'$offset':str(offset),'$where':where})


def view():
    contract = water.scope()[ID]
    require(contract['selected']==list(FIELDS[1:]) and contract['dataset']=='bkwf-xfky', 'field agreement')
    metadata = water.city.describe(ID)
    water.metadata(ID, metadata, contract)
    return metadata


def count(month):
    result, = water.decode(water.city.download(path(month),2048))
    n = int(result['observations'])
    require(0<n<=water.MAX_ROWS[ID], 'empty or over-limit month')
    return n


def records(raw, month, size):
    require(month in MONTHS and 0<len(raw)<=water.LIMIT and 0<size<=water.PAGE, 'month bounds')
    rows = water.decode(raw)
    require(type(rows) is list and len(rows)==size, 'page count')
    for item in rows:
        require(type(item) is dict and set(item)<=set(FIELDS)
                and all(isinstance(v,str) and len(v)<=20000 for v in item.values()), 'selected fields')
        require(re.fullmatch('[a-zA-Z0-9_.~-]{5,90}',item.get('source_row','')), 'city row key')
        stamp=item['sampledatetime']
        require(stamp.startswith(month+'-') and datetime.fromisoformat(stamp).strftime('%Y-%m')==month,
                'collection month')
        yield tuple(item.get(k) for k in FIELDS)


def fingerprint(identity):
    return water.city.digest(water.encode(identity))


def collect(db_path):
    require(not db_path.exists() and not db_path.is_symlink() and 'AZURE_STORAGE_KEY' not in os.environ,
            'fresh uncredentialed collection')
    started = datetime.now(timezone.utc).isoformat()
    first = view()
    monthly = {month:count(month) for month in MONTHS}
    with closing(sqlite3.connect(db_path)) as db:
        db.execute('CREATE TABLE pages(month TEXT,offset_rows INTEGER,body BLOB NOT NULL,PRIMARY KEY(month,offset_rows))')
        db.execute('CREATE TABLE measurements(source_row TEXT PRIMARY KEY,'+
                   ','.join(k+' TEXT' for k in FIELDS[1:])+',month TEXT,offset_rows INTEGER,position INTEGER,'
                   'UNIQUE(month,offset_rows,position),FOREIGN KEY(month,offset_rows) REFERENCES pages(month,offset_rows))')
        for month,total in monthly.items():
            for offset in range(0,total,water.PAGE):
                raw = water.city.download(path(month,offset),water.LIMIT)
                db.execute('INSERT INTO pages VALUES(?,?,?)',(month,offset,raw))
                values = records(raw,month,min(water.PAGE,total-offset))
                db.executemany('INSERT INTO measurements VALUES('+','.join('?' for _ in range(len(FIELDS)+3))+')',
                               ((*row,month,offset,i) for i,row in enumerate(values,1)))
            db.commit()
    require({m:count(m) for m in MONTHS}==monthly, 'monthly totals changed during collection')
    last = view()
    require({k:v for k,v in first.items() if k!='metadata_sha256'}==
            {k:v for k,v in last.items() if k!='metadata_sha256'}, 'source changed during collection')
    return dict(started=started,finished=datetime.now(timezone.utc).isoformat(),metadata=first,
                closing_metadata_sha256=last['metadata_sha256'],monthly=monthly)


def replay(db_path, capture):
    meta = capture['metadata']
    water.metadata(ID,meta,water.scope()[ID])
    monthly = capture['monthly']
    require(sorted(monthly)==list(MONTHS) and all(type(n) is int and 0<n<=water.MAX_ROWS[ID]
            for n in monthly.values()), 'time coverage')
    totals, pages, seen = Counter(), [], set()
    projection = hashlib.sha256()
    with closing(readonly(db_path)) as db:
        check_integrity(db)
        require([r[1] for r in db.execute('PRAGMA table_info(measurements)')]==[*FIELDS,'month','offset_rows','position'],
                'normalized fields')
        require(db.execute('SELECT month,offset_rows FROM pages ORDER BY month,offset_rows').fetchall()==
                [(m,i) for m in MONTHS for i in range(0,monthly[m],water.PAGE)], 'exact page coverage')
        for month,offset,raw in db.execute(PAGES):
            size = min(water.PAGE,monthly[month]-offset)
            pages.append(dict(month=month,offset=offset,rows=size,bytes=len(raw),sha256=water.city.digest(raw),
                              url=water.city.ORIGIN+path(month,offset)))
            actual = db.execute('SELECT * FROM measurements WHERE month=? AND offset_rows=? ORDER BY position',
                                (month,offset))
            for i,(record,row) in enumerate(zip(records(raw,month,size),actual,strict=True),1):
                require((*record,month,offset,i)==row and record[0] not in seen,'original and projection parity')
                seen.add(record[0])
                projection.update(water.encode(record))
                totals[month]+=1
        require(totals==monthly and len(seen)==db.execute('SELECT COUNT(*) FROM measurements').fetchone()[0],
                'all projected rows')
        missing = {k:db.execute('SELECT COUNT(*) FROM measurements WHERE '+k+' IS NULL').fetchone()[0] for k in FIELDS}
        parameters = db.execute('SELECT COUNT(DISTINCT analyte) FROM measurements').fetchone()[0]
        samples = db.execute('SELECT COUNT(DISTINCT sampleid) FROM measurements').fetchone()[0]
    identity = dict(source=ID,dataset=meta['dataset'],scope=water.PIN,fields=list(FIELDS),
                    revision=meta['rowsUpdatedAt'],dictionary_sha256=fingerprint(meta['fields']),
                    pages=pages,normalized_sha256=projection.hexdigest())
    summary = dict(monthly=monthly,observations=len(seen),distinct_analytes=parameters,
                   distinct_reported_sample_ids=samples,missing=missing,facility_links=0,public_rows=0,limits=SCOPE)
    return identity,summary


def qualify():
    root = Path(os.environ['RUNNER_TEMP']).resolve()
    require(not root.is_relative_to(water.ROOT) and not os.environ.get('AZURE_STORAGE_KEY'), 'isolated review')
    os.umask(0o077)
    with TemporaryDirectory(dir=root) as tmp:
        db = Path(tmp)/'projection.sqlite3'
        capture = collect(db)
        identity,summary = replay(db,capture)
        proof = dict(identity=identity,summary=summary,source_sha256=fingerprint(identity),
                     summary_sha256=fingerprint(summary),database_sha256=sha(db),captured=capture['finished'],
                     metadata_sha256=capture['metadata']['metadata_sha256'],
                     closing_metadata_sha256=capture['closing_metadata_sha256'])
        with (root/'distribution-counts.json').open('xb') as output:
            output.write(water.encode(proof))
        print('FS-184',proof['source_sha256'],summary['observations'],summary['monthly'])


if __name__=='__main__':
    qualify()
