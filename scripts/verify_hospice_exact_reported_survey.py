"""Read-only FS-021 coverage oracle for the exact Hospice survey route."""
import argparse, collections, hashlib, json, pathlib, re, subprocess, tempfile

M="2c68f65cd425f22763d4ac5c652e702a12869124d00ca57058ac480e1dd895d3"
S="a553bf377fa9a6fb4ec27c11c822bfe4f65c22ca9a5cec84c2010623c9817ef6"
REPORTERS={"State Agency":"posted_state_agency_factual_review_candidate","ACHC":"posted_ao_factual_review_candidate","TJC":"posted_ao_factual_review_candidate"}
KEYS=("state","ccn","event","date","reporter","edition")

def pin(path,sha):
    raw=path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==sha,path
    return json.loads(raw)

def main():
    a=argparse.ArgumentParser()
    a.add_argument("--pack",type=pathlib.Path,required=True)
    a.add_argument("--product-js",type=pathlib.Path,required=True)
    opt=a.parse_args()
    m=pin(opt.pack/"manifest.json",M)
    assert m["source"]["source_sha256"]==S and m["source"]["held_observations"]==10532
    assert len(m["shards"])==54
    groups=collections.defaultdict(list)
    rows,expected,opaque=0,0,0
    js=opt.product_js.read_text()
    start=js.index("const hospiceSurveyRefKeys=");stop=js.index("function renderHospiceSurveyRows",start)
    ref=js[start:stop]
    literal=re.search(r"\bfunction fiscalDate\(v\)\{[^\n]+",js).group()
    script=r"""
const fs=require('node:fs');const assert=require('node:assert/strict');
const edition=process.argv[2],hospiceSurveySource=edition;/*HELPER*/
const rows=JSON.parse(fs.readFileSync(0,'utf8'));
let rejected=0;
for(const [r,e] of rows){
 const actual=hospiceSurveyRowRef(r);
 assert.deepEqual(actual,e);
 if(!actual)continue;
 const url=new URLSearchParams(actual);
 assert(hospiceSurveyRefMatches(r,actual));
 for(const [k,v] of [['event',actual.event+'9'],['date',actual.date==='2026-09-30'?'2026-09-29':'2026-09-30'],['ccn','ZZZZZZ'],['state','ZZ'],['reporter','CHAP'],['edition','0'.repeat(64)]]){
   const bad=new URLSearchParams(url);bad.set(k,v);const key=hospiceSurveyRef(bad);
   assert(!key||!hospiceSurveyRefMatches(r,key));rejected++;
 }
 const bad=new URLSearchParams(url);bad.append('event',actual.event);
 assert.equal(hospiceSurveyRef(bad),null);rejected++;
 assert.equal(hospiceSurveyRef(new URLSearchParams('state=AK&q=021500')),undefined);
}
console.log(rejected);
""".replace("/*HELPER*/",literal+"\n"+ref)
    with tempfile.TemporaryDirectory() as temp:
        node=pathlib.Path(temp)/"oracle.cjs";node.write_text(script)
        rejected=0
        for state,p in sorted(m["shards"].items()):
            data=pin(opt.pack/"shards"/f"{state}.json",p["sha256"])
            assert data["state"]==state and data["source_sha256"]==S and len(data["rows"])==p["rows"]
            rows+=len(data["rows"]); fixtures=[]
            for x in data["rows"]:
                if x[12]=="held_opaque_compound":
                    assert x[10] is None
                    opaque+=1
                ok=(x[28] is True and (x[5],x[11],x[12],x[27])==("documented_same_state","qualified","prior_qualified","hospice_directory_candidate"))
                key=None
                if ok:
                    assert REPORTERS[x[6]]==x[26] and (x[6]=="State Agency" or x[9]>="2022-10-01")
                    assert x[1]==state and re.fullmatch(r"[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*",x[10]) and len(x[10])<=64
                    parts=(state,x[4],x[10],x[9],x[6],S)
                    key=dict(zip(KEYS,parts))
                    groups[parts].append(x)
                    expected+=1
                fixtures.append((x,key))
            result=subprocess.run(["node",str(node),S],input=json.dumps(fixtures),text=True,check=True,capture_output=True)
            rejected+=int(result.stdout)
    assert (rows,expected,len(groups),sum(len(v)>1 for v in groups.values()),rejected)==(78509,57439,11975,8861,402073)
    assert all(len({r[7] for r in v})==len({r[13] for r in v})==1 for v in groups.values())
    fixture=groups[("AK","021500","65912-H1","2025-03-13","State Agency",S)]
    assert [x[0] for x in fixture]==list(range(1785,1791))
    assert collections.Counter(x[23] for x in fixture)=={"memo":2,"no_tag_reported":1,"nonmemo_tag":3}
    print(json.dumps(dict(source="FS-021",shards=len(m["shards"]),rows=rows,qualified_group_rows=expected,groups=len(groups),multirow=8861,rejected=rejected,opaque_event_observations_without_qualified_event=opaque,fixture_ordinals=[x[0] for x in fixture]),sort_keys=True))
if __name__=="__main__":
    main()
