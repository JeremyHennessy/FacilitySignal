from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from scripts import snf_expense_admission as expenses


class SNFExpenseRelease(TestCase):
    def test_signed_release(self):
        p=expenses.policy()
        self.assertEqual(p["reported"],128160)
        self.assertEqual(p["states"]["Plant operation, maintenance and repairs"],
                         {"positive":13383,"absent":8,"subscripts":17})
        self.assertFalse(expenses.check_manifest(dict(files=[])))
        with patch.object(expenses.citations,"check_manifest",return_value=True):
            m=dict(files=[dict(expenses.FILE)],snf_statement=dict(expenses.LINEAGE))
            self.assertTrue(expenses.check_manifest(m,required=True))
            for change in (
                lambda x:x.pop("snf_statement"),
                lambda x:x["files"].pop(),
                lambda x:x["snf_statement"].update(held=0),
                lambda x:x["files"][0].update(origin="approved-checkout"),
                lambda x:x["files"].append(dict(expenses.FILE,path="web/duplicate")),
                lambda x:x["files"].append(dict(expenses.FILE,path="web/private",sha256=expenses.source.PRIVATE)),
                lambda x:x["files"].append(dict(expenses.FILE,path="product/cms-snf-expenses/other",sha256="0"*64))
            ):
                bad=deepcopy(m)
                change(bad)
                with self.assertRaises(ValueError):
                    expenses.check_manifest(bad,required=True)
        with self.assertRaises(ValueError):
            expenses.check_manifest(m,required=True)
        with self.assertRaises(ValueError):
            expenses.validate(b"{}")
        with patch.object(expenses,"DECISION","1"*64),self.assertRaises(ValueError):
            expenses.policy()
        with patch.dict(expenses.os.environ,{},clear=True),patch.object(expenses.source,"Reader") as reader:
            with self.assertRaises(ValueError):
                expenses.append_projection(expenses.ROOT,expenses.ROOT,{})
            reader.assert_not_called()
