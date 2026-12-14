from collections import defaultdict
import sqlite3
from unittest import TestCase

from scripts import deliver_snf_fiscal_infrastructure as delivery
from test_deliver_hospital_periods import Memory

s=delivery.snf


class Fake(Memory):
    bind=delivery.Store.bind


class SNFFiscal(TestCase):
    def test_coordinate_and_signed_values(self):
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE numeric_cells(report_key,worksheet,line,col,value_text)")
        populate="INSERT INTO numeric_cells VALUES (?,?,?,?,?)"
        db.executemany(populate,[("1","A000000","00500","00100","-1.0"),
                                ("1","A000000","00500","00300","0"),
                                ("1","A000000","00501","00200","25"),
                                ("2","A000000","00100","00100","250"),
                                ("1","C000000","10000","00200","120")])
        values=defaultdict(dict)
        held=defaultdict(int)
        s.collect(db,{"1"},values,held)
        self.assertEqual(values,{"1":{"A:5:1":-1,"A:5:3":0,"Total Charges":120}})
        self.assertEqual(held,{"1":4})
        with self.assertRaises(ValueError):
            s.collect(db,{"1"},values,held)
        for raw in ("","1.5","bad","9007199254740992"):
            with self.assertRaises(ValueError):
                s.parse(raw)

    def test_exact_form_and_subscript_states(self):
        cohort=s.authority()
        self.assertEqual(len(cohort),13408)
        r=cohort[0]
        test=[1,2,3,1,None,2,1,2,4,0,3,3,7,1,9,-2,2,0,3,8]
        row=[[r[k] for k in s.KEYS],test,4]
        proof=s.describe([row],[r])
        self.assertEqual(proof["trial_balance"]["plant_operation_maintenance_repairs"],{"subscripts":1})
        self.assertEqual(proof["trial_balance"]["movable_equipment"],{"incomplete":1})
        self.assertEqual(proof["trial_balance"]["housekeeping"],{"disagrees":1})
        self.assertEqual(proof["measure_states"]["A:100:3"],{"zero":1})
        with self.assertRaises(ValueError):
            s.describe([row],[cohort[1]])
        with self.assertRaises(ValueError):
            s.parity(cohort,defaultdict(dict))

    def test_immutable_objects_and_full_cohort_readback(self):
        cohort=s.authority()
        rows=[[[r[k] for k in s.KEYS],[None]*20,0] for r in cohort]
        raw=s.encode(dict(s.header(),records=rows))
        store=Fake()
        store.writable=True
        result,writes=delivery.publish(store,cohort,raw,"bootstrap-1-1","e"*40)
        self.assertEqual(writes,2)
        self.assertEqual(result["counts"]["reports"],13408)
        store.writable=False
        self.assertEqual(delivery.verify(store,cohort,result["receipt_sha256"]),result)
        with self.assertRaises(ValueError):
            delivery.verify(store,cohort,"f"*64)
        store.objects[store.obj]=raw[:-1]+b" "
        with self.assertRaises(ValueError):
            delivery.verify(store,cohort)
        with self.assertRaises(ValueError):
            delivery.trusted({})
        with self.assertRaises(ValueError):
            delivery.Store.__new__(delivery.Store).create("x",None,0,"")
