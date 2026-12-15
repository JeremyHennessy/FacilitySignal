from unittest import TestCase
from unittest.mock import patch
from scripts import federal_context_admission as gate


class NationalContext(TestCase):
    def test_scope(self):
        self.assertFalse(gate.check_manifest({'files':[]}))
        with self.assertRaises(ValueError):
            gate.validate(b'{}')
        valid = dict(files=[gate.FILE.copy()],federal_context=gate.policy())
        with patch.object(gate.previous,'check_manifest',return_value=True):
            self.assertTrue(gate.check_manifest(valid,True))
            for file in (dict(gate.FILE,path='web/archive.json'),dict(gate.FILE,bytes=42),
                         dict(gate.FILE,origin='approved-checkout')):
                with self.assertRaises(ValueError):
                    gate.check_manifest(dict(valid,files=[file]))
            with self.assertRaises(ValueError):
                gate.check_manifest(dict(valid,files=[*valid['files'],dict(path='web/quarterly-counts.json',
                                      origin='approved-checkout',sha256='a'*64)]))
        with self.assertRaises(ValueError):
            gate.check_manifest(valid)
