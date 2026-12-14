"""National and jurisdiction-level historical surveillance rates. No facility attribution."""
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path
import urllib.request
from urllib.parse import urljoin

URL = 'https://www.cdc.gov/legionella/php/surveillance/'
BASE = 'https://www.cdc.gov/legionella/'


class CDC(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith(BASE):
            raise ValueError('outside CDC Legionella publication')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, maximum=2_000_000):
    if not url.startswith(BASE):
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


if __name__ == '__main__':
    locate()
