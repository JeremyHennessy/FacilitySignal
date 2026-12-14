import hashlib
import io
import json
import warnings
import unittest
from zipfile import ZipFile
from scripts.verify_nursing_archive_members import KEYS, verify


class MemberGateTests(unittest.TestCase):
    def fixture(self, defect=None):
        lock, profiles, buf = {'sources': []}, {'sources': []}, io.BytesIO()
        fields = [f'field{i}' for i in range(24)]
        with ZipFile(buf, 'w') as z:
            for k in KEYS:
                name = k + '.csv'
                raw = (','.join(fields) + '\n' + ','.join(['x'] * 23 + ['']) + '\n').encode()
                pin = {'key': k, 'release': '2026-10-28', 'sha256': hashlib.sha256(raw).hexdigest(),
                       'bytes': len(raw), 'input_rows': 1, 'download_url': 'https://example.invalid/' + name}
                q = {'source': k, 'period': pin['release'], 'source_sha256': pin['sha256'],
                     'source_bytes': len(raw), 'profiled_rows': 1, 'columns': 24,
                     'fields': [{'ordinal': i+1, 'field': f, 'states': {'blank': int(i == 23)}}
                                for i, f in enumerate(fields)]}
                if k == KEYS[0]:
                    if defect == 'header': q['fields'][0]['field'] = 'changed'
                    if defect == 'blank': q['fields'][23]['states']['blank'] = 0
                    if defect == 'pin': q['source_sha256'] = '0' * 64
                    if defect == 'size': raw += b' '
                    if defect == 'hash': raw = raw.replace(b'x', b'y')
                    if defect == 'missing': name = 'different.csv'
                    if defect == 'duplicate': z.writestr('other/' + name, raw)
                z.writestr('publisher/' + name, raw)
                lock['sources'].append(pin)
                profiles['sources'].append(q)
        return buf, lock, profiles

    def check(self, defect=None):
        buf, lock, profiles = self.fixture(defect)
        with ZipFile(buf) as z:
            return verify(z, lock, profiles)

    def test_pass(self):
        r = self.check()
        self.assertEqual(set(r['sources']), set(KEYS))
        self.assertFalse(r['publication_authorized'])
        self.assertFalse(r['publisher_manifest_verified'])

    def check_manifest(self, defect=None):
        old, lock, profiles = self.fixture()
        dest, records = io.BytesIO(), []
        with ZipFile(old) as prior, ZipFile(dest, 'w') as z:
            for k, pin, dataset in zip(KEYS, lock['sources'], ['r5ix-sfxw', 'ifjz-ge4w']):
                pin['catalog_id'] = dataset
                modified = '2026-10-01'
                if k == KEYS[0] and defect == 'future':
                    modified = '2026-11-01'
                filename = f'{dataset}_{modified}_{k}.csv'
                b = prior.read('publisher/' + k + '.csv')
                z.writestr(filename, b)
                resource = {'filename': filename, 'mime_type': 'text/csv', 'filesize': len(b)}
                records.append({'dataset_id': dataset, 'modified_date': modified, 'type': 'individual',
                                'private': False, 'access_level': 'public', 'resources': [resource]})
                if k == KEYS[0]:
                    if defect == 'wrong_path':
                        resource['filename'] = 'unrelated.csv'
                    if defect == 'private':
                        records[-1]['private'] = True
                    if defect == 'wrong_size':
                        resource['filesize'] += 1
                    if defect == 'wrong_type':
                        resource['mime_type'] = 'application/pdf'
                    if defect == 'duplicate_resource':
                        records[-1]['resources'].append(dict(resource))
                    if defect == 'disguised_member':
                        z.writestr('subfolder/' + filename.upper(), b)
                    if defect == 'duplicate_member':
                        with warnings.catch_warnings():
                            warnings.simplefilter('ignore', UserWarning)
                            z.writestr(filename, b)
                    if defect == 'literal_alias':
                        z.writestr(k + '.csv', b)
            if defect == 'duplicate_dataset':
                records.append(dict(records[0]))
            if defect != 'missing_manifest':
                raw = json.dumps(records).encode()
                if defect == 'duplicate_key':
                    raw = raw.replace(b'"private": false', b'"private": true, "private": false', 1)
                z.writestr('manifest.json', raw)
                if defect == 'duplicate_manifest':
                    z.writestr('subfolder/manifest.json', raw)
        with ZipFile(dest) as z:
            return verify(z, lock, profiles, require_manifest=True)

    def test_manifest_pass_without_weakening_content_pin(self):
        r = self.check_manifest()
        self.assertTrue(r['publisher_manifest_verified'])
        self.assertFalse(r['publication_authorized'])
        self.assertRegex(r['publisher_manifest_sha256'], r'^[0-9a-f]{64}$')
        self.assertEqual(r['sources'][KEYS[0]]['publisher_manifest_member']['dataset_id'], 'r5ix-sfxw')

    def test_manifest_reject(self):
        for defect in ('future', 'wrong_path', 'private', 'wrong_size', 'wrong_type',
                       'duplicate_resource', 'disguised_member', 'duplicate_member',
                       'literal_alias', 'duplicate_dataset', 'missing_manifest',
                       'duplicate_key', 'duplicate_manifest'):
            with self.subTest(defect=defect), self.assertRaises(ValueError):
                self.check_manifest(defect)

    def test_reject(self):
        for defect in ('header', 'blank', 'pin', 'size', 'hash', 'missing', 'duplicate'):
            with self.subTest(defect=defect), self.assertRaises(ValueError):
                self.check(defect)


if __name__ == '__main__': unittest.main()
