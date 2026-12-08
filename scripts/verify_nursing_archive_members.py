"""Read-only exact-byte nursing archive member gate; no extraction or network.

Use only with an authorized publisher ZIP. A pass is byte/schema evidence, not
manifest inclusion, field-use approval, archival readback or publication.
"""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
KEYS = ('nursing-health', 'nursing-fire')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify(z, lock, profiles):
    pins = {x['key']: x for x in lock['sources'] if x['key'] in KEYS}
    profile = {x['source']: x for x in profiles['sources']}
    require(set(pins) == set(profile) == set(KEYS), 'source set')
    result = {}
    for key in KEYS:
        p, q = pins[key], profile[key]
        require(p['release'] == q['period'] == '2026-10-28', 'edition')
        require((p['sha256'], p['bytes'], p['input_rows']) ==
                (q['source_sha256'], q['source_bytes'], q['profiled_rows']), 'profile pin')
        name = PurePosixPath(urlsplit(p['download_url']).path).name
        members = [m for m in z.infolist() if not m.is_dir() and
                   PurePosixPath(m.filename).name.casefold() == name.casefold()]
        require(len(members) == 1, key + ': absent or ambiguous member')
        m = members[0]
        require(m.file_size == p['bytes'], key + ': size mismatch')
        h = hashlib.sha256()
        n = 0
        with z.open(m) as f:
            while chunk := f.read(1024 * 1024):
                n += len(chunk)
                require(n <= p['bytes'], key + ': size overrun')
                h.update(chunk)
        require(n == p['bytes'] and h.hexdigest() == p['sha256'], key + ': byte mismatch')
        fields = q['fields']
        require(q['columns'] == len(fields) == 24 and
                [x['ordinal'] for x in fields] == list(range(1, 25)), 'profile shape')
        blank = [0] * 24
        rows = 0
        with z.open(m) as f, io.TextIOWrapper(f, encoding='utf-8-sig', newline='') as t:
            reader = csv.reader(t, strict=True)
            require(next(reader, None) == [x['field'] for x in fields], key + ': header mismatch')
            for row in reader:
                require(len(row) == 24, key + ': row width')
                rows += 1
                require(rows <= p['input_rows'], key + ': row overrun')
                for i, value in enumerate(row):
                    blank[i] += not value.strip()
        require(rows == p['input_rows'], key + ': row count')
        require(blank == [x['states'].get('blank', 0) for x in fields], key + ': blank counts')
        result[key] = {'sha256': h.hexdigest(), 'bytes': n, 'rows': rows,
                       'columns': 24, 'blank_counts': blank}
    return {'status': 'EXACT_MEMBER_BYTES_AND_SCHEMA_MATCH', 'sources': result,
            'publisher_manifest_verified': False, 'publication_authorized': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    args = parser.parse_args()
    lock = json.loads((ROOT / 'research/snapshot_release_20261125.json').read_text())
    profiles = json.loads((ROOT / 'research/care_compare_citations_raw_field_profiles_20261126.json').read_text())
    with ZipFile(args.archive) as z:
        receipt = verify(z, lock, profiles)
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
