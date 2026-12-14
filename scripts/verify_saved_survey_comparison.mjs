import {readFileSync} from "node:fs";
import assert from "node:assert/strict";
const file=readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const start=file.indexOf("const savedSurveyKinds="),end=file.indexOf("async function savedSurveyComparisonPage(",start);
assert.ok(start>=0&&end>start);
const fx=String.raw`
const counters={directory:0,manifest:0,shard:0};
const key=x=>[x.source,x.state,x.ccn].join(":");
const sourcePins={"home-health":["home","2026-10-21"],"hospice":["hospice","2026-11-20"],"hospital":["hospital","2026-11-12"]};
const need=(x,msg)=>{if(!x)throw Error(msg);};
const hhaSurveySource="home", hospiceSurveySource="hospice", cahSource="cah";
const hhaSurveyRowRef=x=>x.ref,hospiceSurveyRowRef=x=>x.ref,cahSurveyRowRef=x=>x.ref;
const valid=(source,state,ccn,release=sourcePins[source][1])=>({source,state,ccn,release});
const directorySets={
 "home-health":[valid("home-health","AK","A10000"),valid("home-health","AK","A10001"),valid("home-health","WY","W10000")],
 hospice:[valid("hospice","AK","H10000","2026-11-19")],
 hospital:[valid("hospital","AK","123456")]
};
const p=(state,ccn,event,date,reporter,edition)=>({state,ccn,event,date,reporter,edition});
const h=(ccn,ref,state="AK",ok=true)=>Object.assign([],{1:state,4:ccn,27:ok,ref});
const home=[
 h("A10000",p("AK","A10000","G1","2026-07-01","SA","home")),
 h("A10000",p("AK","A10000","G1","2026-07-01","SA","home")),
 h("A10000",p("AK","A10000","G1","2026-07-01","TJC","home")),
 h("A10000",p("AK","A10000","G0","2025-07-01","SA","home")),
 h("A10000",p("AK","A10000","OLD","2026-08-01","SA","old")),
 h("A10000",p("MN","A10000","BAD","2026-08-01","SA","home")),
 h("A10000",p("AK","A99999","BAD","2026-08-01","SA","home")),
 h("A10000",p("AK","A10000","HOLD","2026-08-01","SA","home"),"AK",false),
 h("A10001",null),
];
async function directory(k){counters.directory++;return directorySets[k];}
async function hhaSurveyManifest(){counters.manifest++;return {shards:{AK:{}}};}
async function hospiceSurveyManifest(){throw Error("Should not load unmatched directory");}
async function cahManifest(){counters.manifest++;return {shards:{AK:{}}};}
async function hhaSurveyShard(){counters.shard++;return home;}
async function hospiceSurveyShard(){throw Error("Unexpected hospice shard");}
async function cahLoadRows(){counters.shard++;throw Error("Pinned shard unavailable");}
`;
const api=new Function(fx+file.slice(start,end)+"\nreturn {loadSavedSurveyComparison,valid,counters};")();
const selected=[api.valid("home-health","AK","A10000"),api.valid("home-health","AK","A10001"),
                api.valid("hospice","AK","H10000"),api.valid("hospital","AK","123456")];
const r=await api.loadSavedSurveyComparison(selected,new AbortController().signal);
assert.deepEqual(r.map(x=>x.state),["qualified","no_exact_group","directory_no_match","source_unavailable"]);
assert.equal(r[0].count,3);
assert.deepEqual(r[0].latest.map(x=>[x.event,x.reporter]),[["G1","SA"],["G1","TJC"]]);
assert.ok(r.slice(1).every(x=>x.count===null&&x.latest.length===0));
assert.deepEqual(api.counters,{directory:3,manifest:2,shard:2});
const q=await api.loadSavedSurveyComparison([api.valid("home-health","WY","W10000"),{source:"nursing",ccn:"000001",state:"AK"}],new AbortController().signal);
assert.deepEqual(q.map(x=>x.state),["jurisdiction_absent","not_applicable"]);
assert.deepEqual(api.counters,{directory:4,manifest:3,shard:2});
await assert.rejects(api.loadSavedSurveyComparison([selected[0],selected[0]],new AbortController().signal),/Invalid saved survey comparison scope/);
const c=new AbortController();c.abort();
await assert.rejects(api.loadSavedSurveyComparison(selected,c.signal),{name:"AbortError"});
console.log("PASS: exact provider/edition, distinct authorities and dates, absent and unavailable states, four-record scope, deduplicated shard requests, and cancelled reads");
