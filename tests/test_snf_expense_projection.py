from unittest import TestCase

from scripts import snf_expense_projection as study


class SNFProjection(TestCase):
    def test_projection_preserves_sources_and_withholds_subscripts(self):
        self.assertEqual(study.scope()["counts"]["providers"],12894)
        amounts=[None,40,40,None,None,None,-1,44,43,0,15,15,2,1,3,60,45,105,90,110]
        self.assertEqual(study.select(amounts,0),[40,None,43,15,3,60,45,105,90,110])
        self.assertEqual(study.select(amounts,4),[40,None,None,15,3,60,45,105,90,110])
        for mask in (32,True,64,-1):
            with self.assertRaises(ValueError):
                study.select(amounts,mask)
        amounts[8]=45
        with self.assertRaises(ValueError):
            study.select(amounts,0)
        amounts[17]=106
        with self.assertRaises(ValueError):
            study.select(amounts,4)

    def test_no_leakage_or_ambiguous_status(self):
        r=study.s.authority()[0]
        identity=[r[k] for k in study.s.KEYS]
        values=[None,0,None,-5,3,1,2,3,7,8]
        result=study.summarize([[identity,values,4]],[r])
        self.assertEqual(result["reported"],8)
        for name,expected in zip(study.LABELS,("absent","zero","subscripts","negative")):
            self.assertEqual(result["states"][name],{expected:1})
        with self.assertRaises(ValueError):
            study.summarize([[identity,values,8]],[r])
        with self.assertRaises(ValueError):
            study.Reader.__new__(study.Reader).create("x")
        with self.assertRaises(ValueError):
            study.evaluate(b"{}")
        with self.assertRaises(ValueError):
            study.main({})
