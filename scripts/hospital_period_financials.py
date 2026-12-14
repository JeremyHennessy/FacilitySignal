"""Private FY2024 hospital report-level accounting projection, never a Pages source.

Reuse the exact cohort and certificate from the full RPT, alpha and numeric
comparison. Only reported source literals are stored. No amount is assigned to
a manager, physical property, vendor, incident or transaction. Units, form
applicability and public use are separate from source and arithmetic parity.
"""
from collections import Counter, defaultdict
from contextlib import closing
from decimal import Decimal, ROUND_HALF_UP, localcontext
from hashlib import sha256
import json
from pathlib import Path

from scripts import audit_hospital_alpha_recovery as h
from scripts import restore_hospital_profile as restore
from scripts.regulatory_blob_delivery import decode

require = h.require
CERT = "d0f242bf90f113661aba5979c745a4a056ecbebe595df56250330ce5defe0e01"
CAPACITY = "48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5"
PUF = "bde32414133a7b4ae0bb092654f805ad9d20335764cb4f91feeb4ca129c4e782"
BASE = {k:v for k,v in h.cells.COORDS.items() if k[0] == "A000000"}
DIRECT = h.cells.direct_cells()
FUNDS = {12:"Land",13:"Land Improvements",15:"Buildings",17:"Leasehold Improvements",
         19:"Fixed Equipment",23:"Major Movable Equipment",25:"Minor Equipment Depreciable",
         30:"Total Fixed Assets",36:"Total Assets"}
G = {name:[("G000000",f"{line:03}00",f"{col:03}00") for col in range(1,5)]
     for line,name in FUNDS.items()}
RATE = ("E00A18A","04500","00100")
LABOR = [("S300002","01100",c) for c in ("00400","00500","00600")]
SELECT = sorted(set(BASE) | set(DIRECT) | {c for group in G.values() for c in group} | {RATE} | set(LABOR))
ORDER = tuple(BASE.values()) + tuple(n for n in DIRECT.values() if n!="Number of Beds") + tuple(G)
KEYS = ("report_key","ccn","state","period_begin","period_end")


def encode(doc):
    return (json.dumps(doc,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def authority():
    reg = decode((h.ROOT/"research/hospital_property_cost_semantics_20261129.json").read_bytes())
    proof = reg["retained_archive_and_hospital_report_profile_20261214"]
    require(sha256(encode(proof).rstrip()).hexdigest()==CERT, "full cohort certificate")
    p = proof["counts"]
    require(p["archive_sha256"]==h.SOURCE and p["extension_sha256"]==h.EXTENSION and
            p["cohort_reports"]==3561 and p["numeric_rows"]==h.TOTAL and
            p["public_serving_allowed"] is False, "source scope")
    prior = h.pinned_json(h.ROOT/"research/hcris_three_way_candidates_20261126.json",
                          "bddd4c5fa098d940f48757443ce7fc8417e0adc6")["forms"]["hospital"]
    require(prior["puf_sha256"]==PUF and len(set(ORDER))==len(ORDER)==38, "PUF and field scope")
    _, cohort = h.capacity_scope(prior)
    return cohort,p


def certified_states(proof):
    """All populated base cells in this exact population had one matching code AND label.

    This proof is universal only when every other bucket is absent-only.
    Do not infer a label for missing cells, another edition or a subscript.
    """
    states = {}
    for name in BASE.values():
        g = proof["base_code_and_text_states"][name]
        require(set(g)=={"no_base_label","standard_text_candidate"} and
                set(g["no_base_label"])=={"absent"} and
                set(g["standard_text_candidate"]) <= {"positive","negative","zero","absent"}, "label proof")
        c = Counter(g["standard_text_candidate"]) + Counter(g["no_base_label"])
        require(sum(c.values())==3561,"base cohort")
        states[name]=dict(c)
    for name in DIRECT.values():
        d = proof["matched_report_parity"][name]
        expected = proof["puf_state_counts"][name]
        require(d=={state:{"archive_absent" if state=="stored_null_unresolved" else "equal_decimal":n}
                    for state,n in expected.items()}, "direct comparison")
        states[name]={("absent" if k=="stored_null_unresolved" else k):v for k,v in expected.items()}
    return states


def coordinates():
    return {**{name:[list(k)] for k,name in {**BASE,**DIRECT}.items() if name!="Number of Beds"},
            **{name:[list(c) for c in coords] for name,coords in G.items()}}


def metadata():
    return dict(version=1,archive=h.SOURCE,puf=PUF,cohort=CAPACITY,certificate=CERT,
                keys=list(KEYS),order=list(ORDER),cells=coordinates(),g_fields=list(G),
                form="CMS-2552-10",public_serving=False,monetary_scale_qualified=False)


def select_cells(db, ids, found):
    # The retained SQLite covering range is on (source_year, report_key).
    # Read only this cohort's records and the exact line/column tuples once.
    marks = ",".join(["(?,?,?)"]*len(SELECT))
    sql = ("SELECT report_key,worksheet,line,col,value_text,value_state FROM numeric_cells "
           "INDEXED BY numeric_report_lookup WHERE source_year='2024' AND report_key IN ("+
           ",".join("?" for _ in ids)+") AND (worksheet,line,col) IN ("+marks+")")
    for k,w,l,c,v,state in db.execute(sql,list(ids)+[x for cell in SELECT for x in cell]):
        coord = (w,l,c)
        require(k in ids and coord not in found[k] and h.cells.value_state(v)==state, "ambiguous or invalid cell")
        found[k][coord]=v


def compare_funds(value, columns):
    # No zero fill. A balance is eligible only when the selected file actually
    # reports it and the sum of the observed fund columns exactly reproduces it.
    if "" in columns:
        return None, "blank"
    present=[Decimal(x) for x in columns if x is not None]
    if value is None:
        return None, "both_absent" if not present else "puf_null"
    if not present:
        return None, "no_fund"
    with localcontext() as ctx:
        ctx.prec=80
        if sum(present)!=Decimal(value):
            return None, "conflict"
    return value, "equal_one" if len(present)==1 else "equal_multiple"


def wage_check(values):
    if any(x in (None,"") for x in values):
        return "incomplete"
    amount,hours,rate=map(Decimal,values)
    if hours<=0:
        return "nonpositive_hours"
    with localcontext() as ctx:
        ctx.prec=80
        implied=(amount/hours).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
    return "equal" if rate==implied else "different"


def build(cohort,proof,found,selected):
    expected=certified_states(proof)
    rows=[]
    rate,wages,beds=Counter(),Counter(),Counter()
    for x in cohort:
        key=x["report_key"]
        cell=found[key]
        puf=selected[key]
        amounts={}
        for k,name in BASE.items():
            amounts[name]=cell.get(k)
        for k,name in DIRECT.items():
            raw=cell.get(k)
            require((raw is None and puf[name] is None) or
                    (raw not in ("",None) and puf[name] is not None and Decimal(raw)==Decimal(puf[name])),
                    "single cell direct match")
            if name=="Number of Beds":
                actual=x["measures"]["available_beds_at_period_end"]
                require((raw is None and actual is None) or
                        (raw is not None and Decimal(raw)==actual),"capacity parity")
                beds["absent" if raw is None else h.cells.value_state(raw)]+=1
            else:
                amounts[name]=puf[name]
        status=[]
        for name,coords in G.items():
            amounts[name],state=compare_funds(puf[name],[cell.get(c) for c in coords])
            status.append(state)
        # All retained periods begin before 2024-10-01. An edit sentinel is
        # corroboration only. Do not infer a scale, PPS class or filing status.
        raw=cell.get(RATE)
        require("2023-10-01"<=x["period_begin"]<"2024-10-01","date boundary")
        rate[("absent" if raw is None else "blank" if not raw else
              "nonpositive" if Decimal(raw)<=0 else "exact" if Decimal(raw)==Decimal("435.60") else
              "other_positive")]+=1
        wages[wage_check([cell.get(k) for k in LABOR])]+=1
        rows.append([[x[k] for k in KEYS],[amounts[n] for n in ORDER],status])
    require(beds==expected["Number of Beds"], "bed count gate")
    raw=encode(dict(metadata(),records=rows,checks=dict(wage=dict(wages),rate=dict(rate))))
    validate(raw,cohort,proof)
    return raw


def validate(raw,cohort,proof):
    require(0<len(raw)<8_000_000,"size bound")
    data=decode(raw)
    rows,checks=data.pop("records"),data.pop("checks")
    require(data==metadata() and len(rows)==len(cohort)==3561 and
            set(checks)=={"wage","rate"}, "private schema")
    for key,allowed in (("wage",{"incomplete","nonpositive_hours","equal","different"}),
                        ("rate",{"absent","blank","nonpositive","exact","other_positive"})):
        c=checks[key]
        require(set(c)<=allowed and all(type(n) is int and n>0 for n in c.values()) and sum(c.values())==3561,
                "control population")
    states={n:Counter() for n in ORDER}
    funds={n:Counter() for n in G}
    fractional=Counter()
    for (identity,amounts,status),x in zip(rows,cohort,strict=True):
        require(identity==[x[k] for k in KEYS] and type(amounts) is list and type(status) is list,
                "identity and period parity")
        for n,v in zip(ORDER,amounts,strict=True):
            state="absent" if v is None else h.cells.value_state(v)
            require(state!="blank","empty literal")
            states[n][state]+=1
            if v is not None and Decimal(v)!=Decimal(v).to_integral_value():
                fractional[n]+=1
        for name,gate in zip(G,status,strict=True):
            require(gate in ("equal_one","equal_multiple","both_absent","puf_null","blank","no_fund","conflict")
                    and ((amounts[ORDER.index(name)] is not None)==gate.startswith("equal_")), "fund use")
            funds[name][gate]+=1
    for name,buckets in certified_states(proof).items():
        if name!="Number of Beds":
            require(states[name]==buckets,"prior signed counts differ")
    for name in G:
        expect=proof["puf_state_counts"][name]
        eligible=sum(n for k,n in funds[name].items() if k.startswith("equal_"))
        require(eligible<=3561-expect.get("stored_null_unresolved",0) and
                all(states[name].get(k,0)<=expect.get(k,0) for k in ("positive","zero","negative")),
                "fund value domain")
    require(encode(dict(data,records=rows,checks=checks))==raw,"canonical projection")
    return dict(reports=len(rows),providers=len({(r["state"],r["ccn"]) for r in cohort}),
                fields=len(ORDER),cells=sum(3561-v["absent"] for v in states.values()),states=states,
                funds=funds,non_integral=fractional,checks=checks)


def read_selected(path,cohort,proof):
    selected={}
    with closing(h.cells.ro(path)) as db:
        fields=db.execute("SELECT report_key,measures_json FROM hospital_cost_report")
        states=h.measure_states(fields,{r["report_key"] for r in cohort},comparison=selected)
        require(states==proof["puf_state_counts"],"PUF signed states")
        records=db.execute("SELECT report_key,ccn,state,begin_raw,end_raw FROM hospital_cost_report").fetchall()
        index={k:vals for k,*vals in records}
        require(len(records)==len(index)==6109,"PUF identity cardinality")
        for x in cohort:
            ccn,state,start,end=index[x["report_key"]]
            require([ccn,state]==[x["ccn"],x["state"]] and
                    all(h.three.documented_date(raw)[0]==h.original.formatted_date(x["period_"+key])
                        for key,raw in [("begin",start),("end",end)]),"PUF report period")
    return selected


def materialize(store,work):
    cohort,proof=authority()
    national=restore.ext.national_manifest(store)
    pointer,psha,phead=restore.ext.read_small(store,restore.ext.EXT_POINTER)
    rec=restore.recovered
    require(pointer["release"]==rec.RELEASE and pointer["commit"]==rec.COMMIT and
            pointer["domain"]==restore.ext.EXT_DOMAIN and pointer["receipt"]==rec.COMPLETE and
            pointer["base_receipt_sha256"]==national["receipt_sha256"],"extension lineage")
    doc,digest,head=restore.ext.read_small(store,rec.COMPLETE,pointer["receipt_sha256"])
    files=rec.validate_receipt(doc,national,rec.load_pin())
    pin=next(f for f in files if f["path"]=="extension.sqlite3")
    require(pin["sha256"]==h.EXTENSION and pin["bytes"]==107786240,"extension pin")
    path=work/"extension.sqlite3"
    restore.ext.fetch_verified(store,rec.PAYLOAD+"/extension.sqlite3",pin,path)
    selected=read_selected(path,cohort,proof)
    path.unlink()
    require(restore.ext.read_small(store,rec.COMPLETE,digest)[2]==head,"extension changed")
    ledger=h.pinned_json(h.ROOT/"research/azure_archive_inventory_20261126.json",
                         "1b788ddeb02810d829e781aead0951f52b5e6c2e")
    pins=restore.profile_pins(ledger)
    found=defaultdict(dict)
    ids={x["report_key"] for x in cohort}
    for pin in pins:
        if pin["kind"]!="supplemental_numeric":
            continue
        prefix=restore.source.prefix_for(pin["key"],pin["source_sha256"])
        name=prefix+"/complete.json"
        doc,digest,head=restore.ext.read_small(store,name)
        restore.inv.source_matches(doc,pin,national)
        dbpin=next(f for f in pin["files"] if f["path"]=="projection.sqlite3")
        path=work/"projection.sqlite3"
        restore.ext.fetch_verified(store,prefix+"/files/projection.sqlite3",dbpin,path)
        with closing(h.cells.ro(path)) as db:
            select_cells(db,ids,found)
        path.unlink()
        require(restore.ext.read_small(store,name,digest)[2]==head,"numeric receipt drift")
    restore.ext.unchanged(store,national)
    require(restore.ext.read_small(store,restore.ext.EXT_POINTER,psha)[2]==phead,"extension pointer drift")
    return build(cohort,proof,found,selected)


# Separate these two parts before private persistence. No amounts are duplicated.
PROPERTY=tuple(f"A:{i}:7" for i in range(6,11))+("Total Salaries From Worksheet A",
                "Overhead Non-Salary Costs")+tuple(G)
OTHER=tuple(n for n in ORDER if n not in PROPERTY)


def property_header():
    return dict(archive=h.SOURCE,puf=PUF,cohort=CAPACITY,certificate=CERT,
                keys=list(KEYS),order=list(PROPERTY),cells={k:coordinates()[k] for k in PROPERTY},
                form="CMS-2552-10",g_fields=list(G),version=1)


def split(raw):
    data=decode(raw)
    first,other=[],[]
    for identity,amounts,status in data["records"]:
        first.append([identity,[amounts[ORDER.index(n)] for n in PROPERTY],status])
        other.append([identity[0],[amounts[ORDER.index(n)] for n in OTHER]])
    return (encode(dict(property_header(),records=first)),
            encode(dict(order=list(OTHER),checks=data["checks"],records=other)))


def reassemble(first,other):
    a,b=decode(first),decode(other)
    rows,extra=a.pop("records"),b.pop("records")
    checks=b.pop("checks")
    require(a==property_header() and b==dict(order=list(OTHER)),"private partition metadata")
    combined=[]
    for (identity,values,status),(key,rest) in zip(rows,extra,strict=True):
        require(identity[0]==key,"report alignment")
        items=dict(zip(PROPERTY,values,strict=True)) | dict(zip(OTHER,rest,strict=True))
        combined.append([identity,[items[n] for n in ORDER],status])
    out=encode(dict(metadata(),records=combined,checks=checks))
    require(split(out)==(first,other),"canonical private partitions")
    return out
