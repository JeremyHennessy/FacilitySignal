"""National SDWIS quarterly evidence, limited to aggregate medical service-area history.

The search extract retains primary classifications only. Here the Service Areas member
also covers secondary codes. A water system is never a proxy for a provider or parcel.
"""
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.request import build_opener, Request, HTTPRedirectHandler
from zipfile import ZipFile

from scripts.audit_epa_medical_area import VALID_FORMATS, key_format
from build_combined import require, sha

URL = 'https://echo.epa.gov/files/echodownloads/SDWA_latest_downloads.zip'
DOC = 'https://echo.epa.gov/tools/data-downloads/sdwis-download-summary'
MEDICAL = 'https://echo.epa.gov/help/facility-search/drinking-water-search-results-help'
BASE = ('SUBMISSIONYEARQUARTER', 'PWSID')
FIELDS = {
    'SERVICE_AREAS': BASE + ('SERVICE_AREA_TYPE_CODE', 'IS_PRIMARY_SERVICE_AREA_CODE'),
    'SITE_VISITS': BASE + ('VISIT_ID', 'VISIT_DATE', 'VISIT_REASON_CODE'),
    'LCR_SAMPLES': BASE + ('SAMPLE_ID', 'SAR_ID', 'CONTAMINANT_CODE', 'SAMPLE_MEASURE',
                           'RESULT_SIGN_CODE', 'UNIT_OF_MEASURE'),
    'VIOLATIONS_ENFORCEMENT': BASE + ('VIOLATION_ID', 'VIOLATION_CATEGORY_CODE', 'IS_HEALTH_BASED_IND',
                                     'NON_COMPL_PER_BEGIN_DATE', 'ENFORCEMENT_ID', 'ENF_ACTION_CATEGORY'),
}


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError('unexpected EPA redirect')


def download(path):
    req = Request(URL, headers={'User-Agent': 'FacilitySignal quarterly public drinking water service area analysis'})
    with build_opener(Direct).open(req, timeout=180) as response, path.open('xb') as out:
        require(response.status == 200 and response.geturl() == URL, 'publisher URL')
        while block := response.read(1024*1024):
            out.write(block)
            require(out.tell() <= 800_000_000, 'ZIP budget exceeded')
        require(0 < out.tell() == int(response.headers.get('Content-Length', out.tell())), 'incomplete ZIP')
        return {'url': URL, 'bytes': out.tell(), 'last_modified': response.headers.get('Last-Modified'),
                'retrieved_utc': datetime.now(timezone.utc).isoformat(), 'dictionary': DOC, 'medical_code': MEDICAL}


def records(z, name, meta, wanted=None):
    filename = 'SDWA_' + name + '.CSV'
    entry, = [e for e in z.infolist() if e.filename.upper().split('/')[-1] == filename]
    require(0 < entry.file_size < 7_000_000_000 and not entry.flag_bits & 1, 'EPA member size or encryption')
    with z.open(entry) as f:
        line = f.readline(16384).decode('utf-8-sig')
        require(line.endswith('\n'), 'header length')
        delimiter = max((',', '|', '\t'), key=line.count)
        fields = [x.strip().upper() for x in next(csv.reader([line], delimiter=delimiter, strict=True))]
        require(len(fields) == len(set(fields)) and all(re.fullmatch('[A-Z0-9_]+', k) for k in fields),
                'column names')
        print(name, 'columns', fields, flush=True)
        require(set(fields) >= set(FIELDS[name]), 'missing SDWIS column')
        indices = [fields.index(k) for k in FIELDS[name]]
        n = selected = 0
        # All identifiers, flags, dates and measures used below must be ASCII. Ignore no undecodable bytes.
        reader = csv.reader(io.TextIOWrapper(f, newline='', encoding='latin-1'), delimiter=delimiter, strict=True)
        for row in reader:
            n += 1
            require(len(row) == len(fields), name+' row width')
            if wanted is not None and row[indices[1]].strip() not in wanted:
                continue
            values = tuple(row[i].strip() for i in indices)
            require(all(s.isascii() and len(s) <= 160 for s in values), 'unexpected selected value')
            selected += 1
            yield values
        require(n > 0, 'empty source member')
        meta[name] = dict(member=entry.filename, bytes=entry.file_size, crc32='%08x' % entry.CRC, columns=fields,
                          retained_for_counting=FIELDS[name], rows=n, selected=selected)
        print(name, n, 'rows', selected, 'selected', flush=True)


def year(date):
    for pattern in (r'\d{1,2}/\d{1,2}/(\d{4})', r'(\d{4})-\d{2}-\d{2}'):
        match = re.fullmatch(pattern, date)
        if match:
            return match[1]
    return 'unclassified' if date else 'absent'


def code(s):
    return s if re.fullmatch(r'[A-Za-z0-9./_ -]{1,18}', s) else 'unclassified' if s else 'absent'


def distribution(groups, field):
    result = Counter()
    for values in groups.values():
        v = {x[field] for x in values}
        result[next(iter(v)) if len(v) == 1 else 'conflicting'] += 1
    require(result.total() == len(groups), 'classification count')
    return dict(result)


def events(name, rows, period):
    systems, event, enforcement, links = set(), defaultdict(set), defaultdict(set), set()
    counted = 0
    gaps = Counter()
    for q, pws, identifier, *values in rows:
        counted += 1
        if q != period:
            gaps['different_quarter'] += 1
            continue
        systems.add(pws)
        if not identifier:
            gaps['missing_id'] += 1
            continue
        if name == 'SITE_VISITS':
            date, reason = values
            event[pws, identifier].add((year(date), code(reason)))
        elif name == 'LCR_SAMPLES':
            sar, contaminant, measure, sign, unit = values
            if not sar:
                gaps['missing_result_id'] += 1
                continue
            event[pws, identifier, sar].add((code(contaminant), code(unit), code(sign),
                                            'reported' if measure else 'absent'))
        else:
            category, health, began, action, kind = values
            event[pws, identifier].add((code(category), code(health), year(began)))
            if action:
                enforcement[pws, action].add((code(kind),))
                links.add((pws, identifier, action))
    labels = {'SITE_VISITS': ('visit_year', 'visit_reason'),
              'LCR_SAMPLES': ('contaminant', 'unit', 'sign', 'measure_presence'),
              'VIOLATIONS_ENFORCEMENT': ('category', 'health_based', 'start_year')}
    result = dict(rows=counted, systems=len(systems), distinct_keys=len(event), excluded=dict(gaps),
                  repeated_rows=counted-len(event)-gaps.total(),
                  distributions={key: distribution(event, i) for i, key in enumerate(labels[name])})
    require(result['repeated_rows'] >= 0, 'event count')
    if name == 'VIOLATIONS_ENFORCEMENT':
        result.update(enforcement_keys=len(enforcement), enforcement_category=distribution(enforcement, 0),
                      violation_enforcement_pairs=len(links),
                      violations_with_action=len({(p, v) for p, v, a in links}))
    return result


def profile(path):
    meta, codes, periods = {}, defaultdict(set), Counter()
    with ZipFile(path) as z:
        require(0 < len(z.infolist()) <= 90, 'unexpected archive')
        for q, pws, service, primary in records(z, 'SERVICE_AREAS', meta):
            require(re.fullmatch(r'[0-9Qq /_-]{4,9}', q), 'quarter shape')
            periods[q] += 1
            if service == 'MF':
                require(pws, 'empty MF identifier')
                codes[pws].add(code(primary))
        require(len(periods) == 1 and codes, 'require a single quarterly snapshot with medical service areas')
        period, = periods
        eligible = {p for p in codes if key_format(p) in VALID_FORMATS}
        require(eligible, 'no verified format systems')
        primary = Counter(next(iter(v)) if len(v) == 1 else 'conflicting' for k, v in codes.items() if k in eligible)
        summaries = {}
        for name in ('SITE_VISITS', 'LCR_SAMPLES', 'VIOLATIONS_ENFORCEMENT'):
            summary = events(name, records(z, name, meta, eligible), period)
            require(summary['rows'] == meta[name]['selected'] and summary['systems'] <= len(eligible), 'row balance')
            require('different_quarter' not in summary['excluded'], 'quarter mismatch')
            summaries[name] = summary
    return dict(quarter=period, system_keys=len(codes), eligible_keys=len(eligible), unresolved=len(codes)-len(eligible),
                primary_flag=dict(primary), members=meta, history=summaries,
                public_promotion=False, retained_individual_records=0, facility_links=0,
                scope='Medical Facility service area (MF), including secondary codes, at the snapshot. '
                      'Historical events on those systems may predate the service relationship. '
                      'No medical site attribution, current status, exposure, or water-safety conclusion.')


def run():
    require('AZURE_STORAGE_KEY' not in os.environ, 'no storage credential during source retrieval')
    root = Path(os.environ['RUNNER_TEMP']).resolve()
    with TemporaryDirectory(dir=root) as tmp:
        path = Path(tmp)/'publisher.zip'
        source = download(path)
        source['sha256'] = sha(path)
        summary = profile(path)
        require(sha(path) == source['sha256'], 'archive changed')
    with (root/'sdwis-medical.json').open('x') as f:
        json.dump(dict(publisher=source, summary=summary), f, indent=2, sort_keys=True)


if __name__ == '__main__':
    run()
