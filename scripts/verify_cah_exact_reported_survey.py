"""Verify exact enriched CAH event links against the already admitted CMS corpus."""
import collections
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "web/cms-qcor-cah"
MANIFEST = "ee1bbc91c01ead95af58838a1d6c4733fdbd0aff5e91e5662441618cd8a3dd38"
EDITION = "3155a2152874f5b89767de4834b6e500dcaeed78020a6350b6078c824089c386"
KEYS = ("state", "ccn", "event", "date", "edition")
WORKER = r"""
const fs = require("node:fs"), assert = require("node:assert/strict");
const source = fs.readFileSync(process.argv[1], "utf8");
const begin = source.indexOf("const cahSurveyKeys="), end = source.indexOf("function cahResults", begin);
const date = source.match(/^function fiscalDate.*$/m)[0];
const edition = process.argv[2], payload = JSON.parse(fs.readFileSync(0, "utf8"));
const run = new Function("edition", "payload",
    "const cahSource=edition;\n"+date+"\n"+source.slice(begin,end)+
    "return payload.map(x=>{const k=cahSurveyRowRef(x); if(!k)return null; " +
    "const p=new URLSearchParams(k), checks=[], alternate={state:k.state==='ZZ'?'YY':'ZZ',ccn:k.ccn==='ZZZZZZ'?'YYYYYY':'ZZZZZZ',event:k.event==='ZZZZZZ'?'YYYYYY':'ZZZZZZ',date:k.date==='2020-01-01'?'2020-01-02':'2020-01-01',edition:'0'.repeat(64)};for(const field of cahSurveyKeys){"+
    "const h=new URLSearchParams(p);h.set(field,alternate[field]);const r=cahSurveyRef(h);"+
    "checks.push(!r||!cahSurveyMatches(x,r));}"+
    "const dup=new URLSearchParams(p);dup.append('event',k.event);"+
    "return [k,checks,cahSurveyRef(dup)===null,cahSurveyMatches(x,k)]; });");
const out = run(edition,payload);
const broad = new Function("edition","const cahSource=edition;\n"+date+"\n"+source.slice(begin,end)+
    "return cahSurveyRef(new URLSearchParams({state:'AK',ccn:'021301'}))===undefined;");
assert.equal(broad(edition),true);
process.stdout.write(JSON.stringify(out));
"""

def data(path, sha, byte_count=None):
    buf = path.read_bytes()
    assert hashlib.sha256(buf).hexdigest() == sha, path
    if byte_count is not None:
        assert len(buf) == byte_count, path
    return json.loads(buf)

def main():
    manifest = data(PACK / "manifest.json", MANIFEST)
    assert manifest["source"]["source_sha256"] == EDITION
    assert manifest["summary"]["historical_reduced_comparison"]["same_ordinal_reduced_tuple_matches"] == 56226
    groups = collections.defaultdict(list)
    cross = collections.defaultdict(set)
    rows = refusals = 0
    for state, pin in sorted(manifest["shards"].items()):
        p = data(PACK / "shards" / f"{state}.json", pin["sha256"], pin["bytes"])
        assert p["state"] == state and p["source_sha256"] == EDITION and len(p["rows"]) == pin["rows"]
        test = subprocess.run(["node","-e",WORKER,str(ROOT/"product/product.js"),EDITION],
                              input=json.dumps(p["rows"]),text=True,check=True,capture_output=True)
        observed = json.loads(test.stdout)
        assert len(observed) == len(p["rows"])
        for row, result in zip(p["rows"],observed):
            x = (state,row[1],row[2],row[3],EDITION)
            assert row[4] == state and row[5] == "qualified_postal_code"
            assert re.fullmatch(r"[A-Z0-9]{6}",row[1]) and re.fullmatch(r"[A-Z0-9]{6}",row[2])
            key, failures, duplicate, roundtrip = result
            assert key == dict(zip(KEYS,x)) and failures == [True]*5 and duplicate and roundtrip
            refusals += len(failures)+1
            rows += 1
            groups[x].append(row)
            cross[row[2]].add(x)
    assert (rows,len(groups),refusals) == (56226,10718,337356)
    states = collections.Counter()
    for rs in groups.values():
        associations = {x[12] for x in rs}
        assert len(associations) == 1 and len({x[6] or x[7] for x in rs}) == 1
        state = associations.pop()
        assert state in {"one_exact_ccn_state_candidate","no_ccn_candidate"}
        assert all((x[13] == x[4]) if state == "one_exact_ccn_state_candidate" else x[13] is None for x in rs)
        states[state] += 1
    assert states == {"one_exact_ccn_state_candidate":10329,"no_ccn_candidate":389}
    assert sum(len(v)>1 for v in cross.values()) == 10
    yes=groups["AK","021301","PBIS21","2021-11-23",EDITION]
    no=groups["AK","021303","XLL011","2018-09-19",EDITION]
    assert [x[0] for x in yes] == list(range(238,248))
    assert {x[12] for x in no} == {"no_ccn_candidate"}
    print(json.dumps({"source":"FS-023","admitted_rows":rows,"exact_groups":len(groups),
          "historical_directory_candidate_groups":states["one_exact_ccn_state_candidate"],
          "unlinked_source_groups":states["no_ccn_candidate"],"event_literals_reused":10,
          "selector_refusals":refusals,"fixture_ak_rows":[x[0] for x in yes]},sort_keys=True))

if __name__ == "__main__":
    main()
