"""Synthetic cells, verified public dates and the immutable aggregate certificate only."""
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
import sqlite3
import unittest

from scripts import deliver_hospital_periods as delivery
from scripts import hospital_period_financials as hp


class Memory(delivery.Store):
    def __init__(self):
        self.objects={}
        self.closed=True

    def private(self):
        if not self.closed:
            raise ValueError("not private")

    def exists(self,name):
        return name in self.objects

    def head(self,name):
        raw=self.objects[name]
        return dict(bytes=len(raw),etag=sha256(raw).hexdigest())

    def create(self,name,stream,size,kind):
        if not self.writable or name in self.objects or name not in (self.obj,self.reserved,self.complete):
            raise ValueError("scope")
        self.objects[name]=stream.read()
        return self.head(name)["etag"]

    def list(self,prefix):
        for name in self.objects:
            if name.startswith(prefix+"/"):
                yield dict(name=name,**self.head(name))

    def chunks(self,name,etag):
        if self.head(name)["etag"]!=etag:
            raise ValueError("etag")
        yield self.objects[name]


def fixture(context):
    cohort,proof=context
    selected,found=defaultdict(dict),defaultdict(dict)
    for cell,name in {**hp.BASE,**hp.DIRECT}.items():
        if name=="Number of Beds":
            for x in cohort:
                k=x["report_key"]
                v=x["measures"]["available_beds_at_period_end"]
                selected[k][name]=None
                if v is not None:
                    selected[k][name]=found[k][cell]=str(v)
            continue
        i=0
        for state,n in hp.certified_states(proof)[name].items():
            for x in cohort[i:i+n]:
                k=x["report_key"]
                v={"positive":"2","negative":"-3","absent":None,"zero":"0"}[state]
                if v is not None:
                    found[k][cell]=v
                if cell in hp.DIRECT:
                    selected[k][name]=v
            i+=n
    for name,columns in hp.G.items():
        i=0
        for state,n in proof["puf_state_counts"][name].items():
            for x in cohort[i:i+n]:
                k=x["report_key"]
                v={"positive":"2","negative":"-3","stored_null_unresolved":None,"zero":"0"}[state]
                if v is not None:
                    found[k][columns[0]]=v
                selected[k][name]=v
            i+=n
    return hp.build(cohort,proof,found,selected)


class PeriodTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context=delivery.scope()
        cls.raw=fixture(cls.context)

    def test_all_nonempty_cells_must_have_code_and_text(self):
        p=deepcopy(self.context[1])
        p["base_code_and_text_states"]["A:6:7"]["no_base_label"]={"absent":1730,"positive":1}
        with self.assertRaises(ValueError):
            hp.certified_states(p)

    def test_fund_equations_and_control(self):
        self.assertEqual(hp.compare_funds("1.25",["1.5","-.25",None,None]),("1.25","equal_multiple"))
        self.assertEqual(hp.compare_funds("0",[None]*4),(None,"no_fund"))
        self.assertEqual(hp.compare_funds(None,["0",None,None,None]),(None,"puf_null"))
        self.assertEqual(hp.compare_funds("-2",["-2",None,None,None]),("-2","equal_one"))
        self.assertEqual(hp.compare_funds("3",["2","",None,None]),(None,"blank"))
        self.assertEqual(hp.compare_funds("4",["2","1",None,None]),(None,"conflict"))
        self.assertEqual(hp.wage_check(["221","8","27.63"]),"equal")
        self.assertEqual(hp.wage_check(["221","8","27.62"]),"different")
        self.assertEqual(hp.wage_check(["221","0","8"]),"nonpositive_hours")
        self.assertEqual(hp.wage_check(["221",None,None]),"incomplete")

    def test_shard_filter(self):
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.executescript("""CREATE TABLE numeric_cells(source_year TEXT,report_key TEXT,worksheet TEXT,
            line TEXT,col TEXT,value_text TEXT,value_state TEXT);
            CREATE INDEX numeric_report_lookup ON numeric_cells(source_year,report_key);""")
        db.executemany("INSERT INTO numeric_cells VALUES(?,?,?,?,?,?,?)",[
            ("2024","one","A000000","00600","00700","-2","negative"),
            ("2024","one","A000000","00601","00700","7","positive"),
            ("2024","one","A000000","00600","00701","7","positive"),
            ("2024","two","A000000","00600","00700","4","positive"),
            ("2023","one","A000000","00600","00700","1","positive")])
        found=defaultdict(dict)
        hp.select_cells(db,{"one"},found)
        self.assertEqual(dict(found),{"one":{("A000000","00600","00700"):"-2"}})
        with self.assertRaises(ValueError):
            hp.select_cells(db,{"one"},found)

    def test_false_identity_or_source_fields(self):
        for i,value in [(0,"other"),(2,"ZZ"),(4,"2027-01-03")]:
            d=hp.decode(self.raw)
            d["records"][10][0][i]=value
            with self.assertRaises(ValueError):
                hp.validate(hp.encode(d),*self.context)
        d=hp.decode(self.raw)
        d["public_serving"]=True
        with self.assertRaises(ValueError):
            hp.validate(hp.encode(d),*self.context)
        d=hp.decode(self.raw)
        d["records"][1][1][0]="0"
        with self.assertRaises(ValueError):
            hp.validate(hp.encode(d),*self.context)

    def test_no_held_fields_in_property_component(self):
        a,b=hp.split(self.raw)
        self.assertEqual(hp.reassemble(a,b),self.raw)
        x,y=hp.decode(a),hp.decode(b)
        self.assertFalse(set(x["order"]) & set(y["order"]))
        self.assertEqual(len(x["order"]),16)
        self.assertEqual(len(y["order"]),22)
        self.assertNotIn("checks",x)
        self.assertNotIn("Contract Labor: Direct Patient Care",x["order"])
        y["records"][0][0]="wrong"
        with self.assertRaises(ValueError):
            hp.reassemble(a,hp.encode(y))

    def test_immutable_private_roundtrip(self):
        store=Memory()
        store.writable=True
        d,n=delivery.publish(store,self.context,self.raw,"bootstrap-123-1","a"*40)
        self.assertEqual(n,3)
        fresh=Memory()
        fresh.objects=store.objects
        fresh.bind(d["projection_sha256"])
        self.assertEqual(delivery.verify(fresh,self.context,d["receipt_sha256"]),d)
        self.assertEqual((d["public_rows"],d["counts"]["reports"],d["counts"]["providers"]),(0,3561,3508))
        self.assertFalse(d["monetary_scale_qualified"])
        self.assertNotIn("records",d["counts"])
        other=Memory()
        other.objects=store.objects
        self.assertEqual(delivery.publish(other,self.context,self.raw,"bootstrap-456-1","b"*40),(d,0))
        fresh.closed=False
        with self.assertRaises(ValueError):
            delivery.verify(fresh,self.context,d["receipt_sha256"])
        fresh.closed=True
        fresh.objects[fresh.obj]+=b"x"
        with self.assertRaises(ValueError):
            delivery.verify(fresh,self.context,d["receipt_sha256"])

    def test_workflow_restrictions(self):
        env=dict(GITHUB_REPOSITORY="JeremyHennessy/FacilitySignal",GITHUB_REF="refs/heads/main",
                 GITHUB_RUN_ID="1234",GITHUB_RUN_ATTEMPT="1",GITHUB_SHA="a"*40,GITHUB_JOB="deliver",
                 GITHUB_EVENT_NAME="push",GITHUB_WORKFLOW_REF=delivery.WORKFLOW)
        delivery.trusted(env)
        for name,value in (("GITHUB_JOB","test"),("GITHUB_RUN_ATTEMPT","2"),("GITHUB_EVENT_NAME","pull_request"),
                           ("GITHUB_REF","refs/heads/other"),("GITHUB_WORKFLOW_REF","other")):
            with self.assertRaises(ValueError):
                delivery.trusted({**env,name:value})
        for digest in ("../../../x","0"*63,"F"*64):
            with self.assertRaises(ValueError):
                Memory().bind(digest)
