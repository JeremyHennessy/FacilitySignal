"""NYC DOHMH building water records. Publisher-only field and edition contract."""
import hashlib
import json
import re
import urllib.error
import urllib.request
from pathlib import Path

ORIGIN = 'https://data.cityofnewyork.us'
SOURCES = {'FS-094': 'y4fw-iqfr', 'FS-095': 'f9wb-g8mb',
           'FS-182': 'ji82-xba5', 'FS-183': 'rytv-g5ui', 'FS-184': 'bkwf-xfky',
           'FS-185': '5mxc-f32z', 'FS-186': 'e5aq-a4j2'}


class SameOrigin(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith(ORIGIN + '/'):
            raise ValueError('publisher redirect outside NYC Open Data')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(path, cap):
    req = urllib.request.Request(ORIGIN + path, headers={
        'User-Agent': 'FacilitySignal/1.0 (NYC Open Data public institutional research)',
        'Accept': 'application/json'})
    with urllib.request.build_opener(SameOrigin).open(req, timeout=65) as response:
        body = response.read(cap + 1)
        if response.status != 200 or len(body) > cap:
            raise ValueError('unexpected publisher response')
    return body


def digest(data):
    return hashlib.sha256(data).hexdigest()


def describe(source):
    code = SOURCES[source]
    meta = download('/api/views/' + code + '.json', 2_000_000)
    view = json.loads(meta)
    anonymous = any(g.get('type') == 'viewer' and 'public' in g.get('flags', [])
                    for g in view['grants'] if isinstance(g, dict))
    if view['id'] != code or view['publicationStage'] != 'published' or not anonymous or not view.get('publicationDate'):
        raise ValueError('dataset identity or public status')
    fields = [{k: col.get(k) for k in ('name', 'fieldName', 'dataTypeName', 'description')}
              for col in view['columns'] if not col['fieldName'].startswith(':')]
    if len({c['fieldName'] for c in fields}) != len(fields) or not fields:
        raise ValueError('ambiguous column identity')
    facts = {k: view.get(k) for k in ('name', 'attribution', 'description', 'licenseId',
             'license', 'publicationDate', 'rowsUpdatedAt', 'viewLastModified')}
    facts.update(source=source, dataset=code, fields=fields, metadata_sha256=digest(meta),
                 publisher_notes=view.get('metadata', {}).get('custom_fields', {}),
                 attachments=[obj['filename'] for obj in view.get('metadata', {}).get('attachments', [])])
    return facts


def main():
    contracts = {}
    failed = False
    for source, code in SOURCES.items():
        try:
            contract = describe(source)
            contracts[source] = contract
            print(source, code, 'fields', len(contract['fields']))
            raw = download('/resource/' + code + '.json?$select=count(*)%20as%20records', 2048)
            count = int(json.loads(raw)[0]['records'])
            if count <= 0:
                raise ValueError('empty source')
            contract['row_count'] = count
            print(source, 'publisher count', count)
            # Anonymous ordering and key shapes only. Never return raw records or values.
            fields = [c['fieldName'] for c in contract['fields']
                      if c['fieldName'] in ('bin','bbl','system_id','sampledates','violation_code')]
            query = ':id%20as%20source_row' + ''.join(',' + field for field in fields)
            sample = json.loads(download('/resource/' + code + '.json?$select=' + query +
                                         '&$order=:id&$limit=25', 150_000))
            if len({r['source_row'] for r in sample}) != min(count, 25):
                raise ValueError('source row identifiers')
            contract['shapes'] = {f:sorted({re.sub('[a-zA-Z]', 'A', re.sub('[0-9]', '0', str(r.get(f, ''))))[:45]
                                            for r in sample}) for f in fields + ['source_row']}
        except urllib.error.HTTPError as exc:
            print(source, 'HTTP', exc.code)
            failed = True
        except (KeyError, ValueError, OSError) as exc:
            print(source, type(exc).__name__, str(exc)[:180])
            failed = True
    Path('nyc-contract.json').write_text(json.dumps(contracts, ensure_ascii=False, indent=2) + '\n')
    if failed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
