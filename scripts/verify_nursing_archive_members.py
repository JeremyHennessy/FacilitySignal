"""Read-only exact-byte nursing archive member gate; no extraction or network.

Use only with an authorized publisher ZIP. A pass is byte/schema evidence, not
manifest inclusion, field-use approval, archival readback or publication.
"""
import argparse
import csv
from datetime import date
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


def unique_keys(items):
    parsed = {}
    for k, v in items:
        require(k not in parsed, 'duplicate manifest key')
        parsed[k] = v
    return parsed


def publisher_manifest(z, entries, required=False):
    members = [m for m in entries if not m.is_dir() and
               PurePosixPath(m.filename).name.casefold() == 'manifest.json']
    if not members:
        require(not required, 'publisher manifest required')
        return None, None
    require(len(members) == 1 and members[0].filename == 'manifest.json',
            'ambiguous publisher manifest path')
    m = members[0]
    require(0 < m.file_size <= 128 * 1024 and not m.flag_bits & 1, 'publisher manifest bounds')
    raw = z.read(m)
    require(len(raw) == m.file_size, 'publisher manifest size')
    records = json.loads(raw, object_pairs_hook=unique_keys)
    require(type(records) is list and 0 < len(records) <= 128, 'publisher manifest schema')
    ids = {}
    for r in records:
        require(type(r) is dict and type(r.get('dataset_id')) is str, 'manifest dataset identity')
        k = r['dataset_id']
        require(k not in ids, 'duplicate manifest dataset identity')
        ids[k] = r
    return ids, hashlib.sha256(raw).hexdigest()


def select_member(entries, manifest, pin, name):
    if manifest is None:
        return [m for m in entries if not m.is_dir() and
                PurePosixPath(m.filename).name.casefold() == name.casefold()], None
    k = pin.get('catalog_id')
    require(type(k) is str and k in manifest, 'missing pinned manifest dataset')
    item = manifest[k]
    require(item.get('private') is False and item.get('access_level') == 'public'
            and item.get('type') == 'individual', 'manifest source not public individual')
    modified = item.get('modified_date')
    require(type(modified) is str and date.fromisoformat(modified).isoformat() == modified
            and modified <= pin['release'], 'manifest modification date')
    resources = item.get('resources')
    require(type(resources) is list and len(resources) == 1 and type(resources[0]) is dict,
            'manifest resource cardinality')
    resource = resources[0]
    listed = resource.get('filename')
    require(listed == f'{k}_{modified}_{name}' and resource.get('mime_type') == 'text/csv'
            and type(resource.get('filesize')) is int and resource['filesize'] == pin['bytes'],
            'manifest resource filename/type/size')
    matches = [m for m in entries if not m.is_dir() and
               PurePosixPath(m.filename).name.casefold() in (listed.casefold(), name.casefold())]
    require(len(matches) == 1 and matches[0].filename == listed and not matches[0].flag_bits & 1,
            'ambiguous manifest-linked ZIP member')
    return matches, {'dataset_id': k, 'member': listed, 'modified_date': modified}


def verify(z, lock, profiles, require_manifest=False):
    pins = {x['key']: x for x in lock['sources'] if x['key'] in KEYS}
    profile = {x['source']: x for x in profiles['sources']}
    require(set(pins) == set(profile) == set(KEYS), 'source set')
    result = {}
    entries = z.infolist()
    manifest, manifest_sha = publisher_manifest(z, entries, require_manifest)
    for key in KEYS:
        p, q = pins[key], profile[key]
        require(p['release'] == q['period'] == '2026-10-28', 'edition')
        require((p['sha256'], p['bytes'], p['input_rows']) ==
                (q['source_sha256'], q['source_bytes'], q['profiled_rows']), 'profile pin')
        name = PurePosixPath(urlsplit(p['download_url']).path).name
        members, declared = select_member(entries, manifest, p, name)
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
        if declared:
            result[key]['publisher_manifest_member'] = declared
    receipt = {'status': 'EXACT_MEMBER_BYTES_AND_SCHEMA_MATCH', 'sources': result,
               'publisher_manifest_verified': manifest is not None, 'publication_authorized': False}
    if manifest_sha:
        receipt['publisher_manifest_sha256'] = manifest_sha
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--require-manifest', action='store_true')
    args = parser.parse_args()
    lock = json.loads((ROOT / 'research/snapshot_release_20261125.json').read_text())
    profiles = json.loads((ROOT / 'research/care_compare_citations_raw_field_profiles_20261126.json').read_text())
    with ZipFile(args.archive) as z:
        receipt = verify(z, lock, profiles, require_manifest=args.require_manifest)
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
