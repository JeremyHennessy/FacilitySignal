"""Read the already archived CMS-2540-10 numeric cells for the exact FY2024 cohort.

No publisher call or raw report export. Preserve signed values, absent cells,
subscript indicators and complete-row checks separately. No public admission.
"""
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json

from build_combined import require
from scripts import qualify_hcris_measure_crosswalk as cross
from scripts import qualify_snf_legacy_measure_semantics as legacy
from scripts import snf_public_admission as contract
from scripts.audit_hospital_hcris_restored_numeric import pinned_json

ROOT=cross.ROOT
ARCHIVE="a9937de2e88e083f13f32a1fb92998de3dbbd57d0542761822dc1b55ef5a5336"
PUF="adcef64de8d15b772aa37ca03bba162e78f781d22198b8fbb478810685e6c05c"
LINES=(1,2,5,6,7,100)
NAMES=("buildings_fixtures","movable_equipment","plant_operation_maintenance_repairs",
       "laundry_linen","housekeeping","trial_balance")
A=tuple((f"A:{line}:{col}",("A000000",f"{line:03d}00",f"{col:03d}00"))
        for line in LINES for col in (1,2,3))
C=tuple((name,cross.MAPS["snf"][name][:3]) for name in ("Total Costs","Total Charges"))
CONTROL=("Contract Labor","Number of Beds","Total Bed Days Available")
KEYS=contract.delivery.q.KEYS
SCOPE="research/snf_fiscal_source_scope_20261214.json"
PIN="dc0f14a3d6e4d7302c36fd489c1e045e0c822f570ae07f65b7d3166b33cd9a09"


def encode(doc):
    return (json.dumps(doc,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def header():
    return dict(form="CMS-2540-10",year=2024,version=1,source=ARCHIVE,cohort=cross.SNF_CAPACITY_SHA,
                fields=[k for k,_ in A+C],lines=list(LINES),centers=list(NAMES),keys=list(KEYS),
                columns=["salary","other","total"],unit="as_reported",private=True)


def authority():
    raw=(ROOT/SCOPE).read_bytes()
    policy=json.loads(raw)
    require(sha256(raw).hexdigest()==PIN and policy["header"]==header() and policy["public"] is False,
            "private accounting scope")
    proof=pinned_json(ROOT/"research/hcris_three_way_candidates_20261126.json",
                      "bddd4c5fa098d940f48757443ce7fc8417e0adc6")["forms"]["snf"]
    verified=legacy.qualify(legacy.SOURCE.read_bytes())
    require(verified["matched_reports"]==13772 and proof["publisher_archive_sha256"]==ARCHIVE
            and proof["puf_sha256"]==PUF and proof["nonconflicting_three_way_candidate_reports"]==13408,
            "selected source evidence")
    _,pack=contract.policy()
    cohort=sorted(pack["records"],key=lambda r:r["report_key"])
    require(len(cohort)==len({r["report_key"] for r in cohort})==13408 and
            len({(r["ccn"],r["state"]) for r in cohort})==12894 and
            all(legacy.form_gate("2540-10",date.fromisoformat(r["period_begin"]),
                    date.fromisoformat(r["period_end"]))=="legacy_map_candidate" for r in cohort),"form scope")
    return cohort


def coordinates():
    cells=dict(A+C)
    cells.update({k:cross.MAPS["snf"][k][:3] for k in CONTROL})
    require(len(set(cells.values()))==len(cells)==23,"unique coordinates")
    return {coord:name for name,coord in cells.items()}


def parse(value):
    raw,state=cross.number(value)
    require(raw is not None and state in ("negative","positive","zero"),"unexpected present cell")
    n=Decimal(raw)
    require(abs(n)<=9007199254740991 and n==n.to_integral_value(),"whole source value")
    return int(n)


def collect(db,ids,values,subscripts):
    coords=coordinates()
    indexes={f"{line:03d}":i for i,line in enumerate(LINES)}
    query="""SELECT report_key,worksheet,line,col,value_text FROM numeric_cells
        WHERE (worksheet='A000000' AND substr(line,1,3) IN ('001','002','005','006','007','100'))
           OR (worksheet='C000000' AND line='10000' AND col IN ('00100','00200'))
           OR (worksheet='S300001' AND line='00800' AND col IN ('00100','00200'))
           OR (worksheet='S300002' AND line='01400' AND col='00300')"""
    for key,w,l,c,v in db.execute(query):
        if key not in ids:
            continue
        if w=="A000000" and l[3:]!="00":
            subscripts[key]|=1<<indexes[l[:3]]
            continue
        name=coords.get((w,l,c))
        if name:
            require(name not in values[key],"repeated report cell")
            values[key][name]=parse(v)


def parity(cohort,values):
    control=[]
    for r in cohort:
        key=r["report_key"]
        cells=values[key]
        for column,field in [("Number of Beds","available_beds_at_period_end"),
                             ("Total Bed Days Available","available_bed_days")]:
            require(cells.get(column)==r["measures"][field],"same report bed controls")
        control.append({**{k:r[k] for k in KEYS},"contract_labor_usd":cells.get("Contract Labor")})
    raw=encode(dict(version=1,form="snf",scope=contract.delivery.q.SCOPE,records=control))
    contract.validate_public_bytes(raw)


def describe(rows,cohort):
    counts=defaultdict(Counter)
    equations=defaultdict(Counter)
    for (identity,amounts,mask),r in zip(rows,cohort,strict=True):
        require(identity==[r[k] for k in KEYS] and type(amounts) is list and type(mask) is int
                and 0<=mask<64,"report scope")
        for (k,_),v in zip(A+C,amounts,strict=True):
            require(v is None or (type(v) is int and abs(v)<=9007199254740991),"exact reported integer")
            counts[k]["absent" if v is None else "negative" if v<0 else "zero" if v==0 else "positive"]+=1
        for i,name in enumerate(NAMES):
            a,b,c=amounts[3*i:3*i+3]
            state=("subscripts" if mask&(1<<i) else "incomplete" if None in (a,b,c)
                   else "equal" if a+b==c else "disagrees")
            equations[name][state]+=1
    return dict(reports=len(rows),providers=12894,measure_states=dict(counts),trial_balance=dict(equations),
                archive_rows=13769215,source_exclusions=8,control_sha256=contract.delivery.SHA,
                source_sha256=ARCHIVE,cohort_sha256=cross.SNF_CAPACITY_SHA)


def validate(raw,cohort):
    doc=json.loads(raw)
    require(encode(doc)==raw,"canonical projection")
    rows=doc.pop("records")
    require(doc==header() and len(rows)==len(cohort)==13408,"exact projection")
    return describe(rows,cohort)


def materialize(store,work,cohort):
    ledger=pinned_json(cross.inventory.LEDGER,"1b788ddeb02810d829e781aead0951f52b5e6c2e")
    cross.inventory.totals(ledger)
    national=cross.ext.national_manifest(store)
    parent=next(x for x in ledger["receipts"] if x["kind"]=="publisher" and x["key"]=="hcris-snf-2024-index")
    require(parent["source_sha256"]==ARCHIVE and parent["observations"]==14622,"report index edition")
    path=work/"index.sqlite3"
    cross.load_db(store,parent,national,path)
    parents=cross.read_parents(path,14622)
    ids={r["report_key"] for r in cohort}
    require(ids<=parents.keys() and sum(parents.values())==13769223,"source index")
    wanted={k for k,(f,_,_) in cross.src.LARGE_NUMERIC_SCOPES.items() if f=="snf"}
    pins=[x for x in ledger["receipts"] if x["key"] in wanted and x["source_sha256"]==ARCHIVE]
    require(len(pins)==5 and {p["key"] for p in pins}==wanted,"numeric source coverage")
    values=defaultdict(dict)
    subscripts=defaultdict(int)
    total=0
    excluded=Counter()
    for pin in sorted(pins,key=lambda p:p["ordinal_start"]):
        require(pin["kind"]=="supplemental_numeric","archived source")
        path=work/"cells.sqlite3"
        receipt=cross.load_db(store,pin,national,path)
        with closing(cross.ro(path)) as db:
            row=db.execute("SELECT count(*),min(ordinal),max(ordinal),min(source_year),max(source_year) FROM numeric_cells").fetchone()
            count,lo,hi,first,last=row
            require(count==pin["observations"] and pin["ordinal_start"]<=lo<=hi<=pin["ordinal_end"]
                    and first==last=="2024","shard scope")
            collect(db,ids,values,subscripts)
            total+=count
        path.unlink()
        for field in ("coordinate_review_rows","numeric_syntax_review_rows","unresolved_parent_rows"):
            excluded[field]+=receipt["summary"][field]
    require(total==13769215 and dict(excluded)==dict(coordinate_review_rows=8,numeric_syntax_review_rows=0,
            unresolved_parent_rows=0),"whole source accounting")
    cross.ext.unchanged(store,national)
    parity(cohort,values)
    rows=[]
    for r in cohort:
        key=r["report_key"]
        rows.append([[r[k] for k in KEYS],[values[key].get(k) for k,_ in A+C],subscripts[key]])
    raw=encode(dict(header(),records=rows))
    validate(raw,cohort)
    return raw
