"""FS-187, CDC NNDSS incidence. Two series, no case records or facility associations."""
import csv
import hashlib
import io
import re
import urllib.request

URL = 'https://www.cdc.gov/legionella/php/surveillance/'
ROOT = 'https://www.cdc.gov/wcms/vizdata/Respitory_Viruses/DBD%20Visuals-temp/Legionellosis/'
# Official page and the two dataUrl values resolved from the embedded CDC charts.
# Acquisition proofs 49389393336, 49389591225 and 49390035103.
CHARTS = {
    'jurisdictions': ('incidence-by-state.json', 'aef349fa0aaec88c6b31d0a609a92deaef9cc8f012cc60d1c2dd55061c9eee08',
                      'IncidenceByYearAndState.csv', '39848721c87de9c0c6f1b2ccedec02a11a65d9dc13032355993bfc6aeb1e45ae'),
    'national': ('incidence-by-year.json', 'a05c9edc107d077ec1bd87dfc33011d86d608dddd5e24af2382b262d833cfd5b',
                 'IncidenceByYear_2026-06-17.csv', '9877c15efe28575ab2afabc6728018142e09b8c8b5033881fc3edaa19f178b6b')
}


class Fixed(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError('unexpected CDC redirect')


def fetch():
    result = {}
    for key, (_, _, fname, pin) in CHARTS.items():
        with urllib.request.build_opener(Fixed).open(ROOT + fname, timeout=60) as response:
            raw = response.read(100001)
            if response.status != 200 or hashlib.sha256(raw).hexdigest() != pin:
                raise ValueError('CDC edition changed')
            result[key] = raw
    return result


def parse(key, raw):
    national = key == 'national'
    header = ['Year','Incidence','Status'] if national else ['Jurisdiction','Year','Value']
    data = csv.reader(io.StringIO(raw.decode('cp1252'), newline=''), strict=True)
    if next(data) != header:
        raise ValueError('CDC header')
    rows = []
    seen = set()
    for ordinal, fields in enumerate(data, 1):
        first, second, third = [field.strip() for field in fields]
        location, year, value = ('US', first, second) if national else (first, second, third)
        if not re.fullmatch('[A-Z ]+', location) or not re.fullmatch('[0-9]{4}', year):
            raise ValueError('CDC identifiers')
        status = 'Provisional' if int(year) >= 2024 else 'Observed'
        if national and third != status:
            raise ValueError('CDC national status')
        if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', value) or (location, year) in seen:
            raise ValueError('CDC duplicate or missing rate')
        rows.append([location, int(year), value, status, ordinal])
        seen.add((location, year))
    places = {r[0] for r in rows}
    years = range(2000 if national else 2014, 2026)
    if (seen != {(p, str(y)) for p in places for y in years}
            or (national and places != {'US'})
            or (not national and (len(places) != 52 or not {'NEW YORK', 'NEW YORK CITY'} <= places))):
        raise ValueError('CDC incomplete annual series')
    return rows


def projection(parts):
    if set(parts) != set(CHARTS):
        raise ValueError('CDC series')
    data = {}
    for key, (chart, chart_hash, name, sha) in CHARTS.items():
        if hashlib.sha256(parts[key]).hexdigest() != sha:
            raise ValueError('CDC source hash')
        data[key] = dict(url=ROOT + name, sha256=sha, chart=URL + chart,
                         chart_sha256=chart_hash, rows=parse(key, parts[key]))
    return dict(source='FS-187', publisher='CDC, National Notifiable Diseases Surveillance System',
                url=URL, edition='2026-07-08', measure="Reported Legionnaires’ disease cases per 100,000 population",
                columns=['reporting_area','year','rate','status','source_data_row'],
                scope='Separate national and jurisdiction series. New York and New York City stay separate. '
                      '2024 and 2025 provisional per CDC. No facility, equipment, outbreak or exposure attribution.',
                terms='https://www.cdc.gov/other/imagereuse.html',
                disclaimer='Use of CDC data and links does not imply endorsement by CDC, ATSDR, HHS or the United States Government.',
                series=data)


if __name__ == '__main__':
    projection_data = projection(fetch())
    print('CDC NNDSS', {k:len(d['rows']) for k,d in projection_data['series'].items()})
