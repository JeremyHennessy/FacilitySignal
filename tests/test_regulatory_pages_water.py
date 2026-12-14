from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from scripts import water_admission as gate


class WaterRelease(TestCase):
    def test_admitted_scope(self):
        proof = gate.policy()
        summary = proof['evaluation']['summary']
        self.assertEqual(summary['incidence'],650)
        self.assertEqual(summary['sites'],239)
        self.assertEqual(summary['distribution'],18152)
        self.assertEqual(gate.projection.w.scope()['FS-094']['dataset'],'y4fw-iqfr')
        self.assertFalse(gate.check_manifest(dict(files=[])))
        with patch.object(gate.prior,'check_manifest',return_value=True):
            valid = dict(files=[dict(gate.FILE)],water_evidence=gate.lineage(proof))
            self.assertTrue(gate.check_manifest(valid,required=True))
            for alter in (
                lambda m:m.pop('water_evidence'),
                lambda m:m['files'].clear(),
                lambda m:m['water_evidence']['summary'].update(sites=0),
                lambda m:m['files'][0].update(origin='approved-checkout'),
                lambda m:m['files'].append(dict(gate.FILE,path='web/copy')),
                lambda m:m['files'].append(dict(gate.FILE,path='web/'+gate.projection.delivery.SOURCE)),
                lambda m:m['files'].append(dict(gate.FILE,path='web/other',sha256=proof['linked_sha256'],origin='approved-checkout')),
                lambda m:m['files'].append(dict(gate.FILE,path='product/institutional-water/extra',sha256='f'*64)),
            ):
                changed = deepcopy(valid)
                alter(changed)
                with self.assertRaises(ValueError):
                    gate.check_manifest(changed,required=True)
        with self.assertRaises(ValueError):
            gate.check_manifest(valid,required=True)
        with self.assertRaises(ValueError):
            gate.validate(b'{}')
        with patch.object(gate,'DECISION','f'*64),self.assertRaises(ValueError):
            gate.policy()
        with patch.dict(gate.os.environ,{},clear=True),patch.object(gate.projection,'Reader') as reader:
            with self.assertRaises(ValueError):
                gate.append_projection(gate.ROOT,gate.ROOT,{})
            reader.assert_not_called()
