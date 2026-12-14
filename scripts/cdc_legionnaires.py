"""National and jurisdiction-level historical surveillance rates. No facility attribution."""
import csv
import io
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path
import urllib.request
from urllib.parse import urljoin

URL = 'https://www.cdc.gov/legionella/php/surveillance/'
BASE = 'https://www.cdc.gov/legionella/'


DATA_ROOT = 'https://www.cdc.gov/wcms/vizdata/Respitory_Viruses/DBD%20Visuals-temp/Legionellosis/'
URLS = [DATA_ROOT + f for f in ('IncidenceByYearAndState.csv', 'IncidenceByYear_2026-06-17.csv')]


class CDC(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith(BASE):
            raise ValueError('outside CDC Legionella publication')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, maximum=2_000_000):
    if url not in URLS and not url.startswith(BASE):
        raise ValueError('publisher path')
    with urllib.request.build_opener(CDC).open(url, timeout=50) as response:
        raw = response.read(maximum + 1)
        if response.status != 200 or not raw or len(raw) > maximum:
            raise ValueError('source response')
        return raw


class Charts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if not value or not re.fullmatch(r'[a-zA-Z0-9:/_.-]+\.(json|csv)', value):
                continue
            url = urljoin(URL, value)
            if url.startswith(BASE):
                self.urls.add(url)


def locate():
    raw = fetch(URL)
    parser = Charts()
    parser.feed(raw.decode('utf-8-sig'))
    print('CDC surveillance page', len(raw), hashlib.sha256(raw).hexdigest())
    print('Published resources', sorted(parser.urls))
    if not parser.urls:
        raise ValueError('no CDC surveillance files')
    return sorted(parser.urls)



CHARTS = [URL + 'incidence-by-' + grain + '.json' for grain in ('state', 'year')]


def profile():
    for url in URLS:
        raw = fetch(url, 100_000)
        print('CONTRACT extended bytes', sorted(set(b for b in raw if b >= 128)))
        data = list(csv.reader(io.StringIO(raw.decode('cp1252'))))
        print('CONTRACT', url.rsplit('/', 1)[1], len(raw), hashlib.sha256(raw).hexdigest(),
              len(data), data[:2], data[-1])
        for column in zip(*data[1:]):
            values = set(v.strip() for v in column)
            print('CONTRACT values', len(values), sorted(v for v in values if not re.fullmatch('[0-9.]+', v))[:65])


if __name__ == '__main__':
    profile()
