import hashlib
import io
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

    def test_reject(self):
        for defect in ('header', 'blank', 'pin', 'size', 'hash', 'missing', 'duplicate'):
            with self.subTest(defect=defect), self.assertRaises(ValueError):
                self.check(defect)


if __name__ == '__main__': unittest.main()
