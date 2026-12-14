import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
const file=process.argv[2]||new URL("../product/product.js",import.meta.url);
const code=fs.readFileSync(file,"utf8"),old=process.argv.includes("--old");
const capacity=JSON.parse(fs.readFileSync(process.argv[3]||new URL("../web/hcris-capacity/hospital.json",import.meta.url),"utf8"));
const rows=capacity.records.filter(r=>r.state==="CA"&&r.ccn==="050855");
assert.deepEqual(rows.map(r=>[r.report_key,r.period_begin,r.period_end]),[["775808","2023-10-11","2023-12-31"],["810697","2024-01-01","2024-12-31"]]);
const trace={reads:0};
const context={URLSearchParams,location:{hash:""},historicalPins:{hospital:{form:"hospital"},nursing:{form:"snf"}},baseline:{manifest:{jurisdictions:["CA","AZ"]}},
 serial:1,need:(x,m)=>{if(!x)throw Error(m)},trace,historicalReports:async(source)=>{trace.reads++;return rows},
 directory:async()=>{trace.reads++;return [{source:"hospital",state:"CA",ccn:"050855"}]},
 reportRows:(r)=>r,
};
vm.createContext(context);
function cut(a,b){let i=code.indexOf(a),j=code.indexOf(b,i+1);assert(i>=0&&j>i,"exact source fixtures");return code.slice(i,j);}
vm.runInContext(cut("function parse(){","function set(")+cut(old?"async function historicalReport(":"function exactHistoricalReportQuery("," const period=x.period_begin")+" return x.report_key;\n}\n",context);
const base="source=hospital&state=CA&ccn=050855&report=775808";
function invoke(q,drift){const hash="#historical-report?"+q;context.location.hash=hash;const {p}=vm.runInContext("parse()",context);
 if(drift)context.location.hash="#historical-report?"+drift;
 trace.reads=0;
 return context.historicalReport(p,null,1,hash);
}
assert.equal(await invoke(base),"775808");assert.equal(trace.reads,2);
if(old){assert.equal(await invoke(base+"&report=810697"),"810697");assert.equal(trace.reads,2);
 console.log("Baseline: duplicate report changed the exact record and its fiscal period.");
}else{
 const safe=[base+"&utm_source=x&utm_source=y",base+"&return="+encodeURIComponent("#historical-reports?source=hospital&finance=maintenance")];
 for(const x of safe){assert.equal(await invoke(x),"775808");assert.equal(trace.reads,2);}
 let blocked=0;
 for(const k of ["source","state","ccn","report"]){let q=new URLSearchParams(base);q.delete(k);
  await assert.rejects(invoke(q.toString()),/Invalid or ambiguous exact historical report link/);assert.equal(trace.reads,0);blocked++;
  await assert.rejects(invoke(base+"&"+k+"="+new URLSearchParams(base).get(k)),/Invalid or ambiguous exact historical report link/);assert.equal(trace.reads,0);blocked++;
 }
 for(const x of ["report=810697","r%65port=810697","return=a&return=b"]){
  await assert.rejects(invoke(base+"&"+x,base),/Invalid or ambiguous exact historical report link/);assert.equal(trace.reads,0);blocked++;
 }
 assert.equal(await invoke(base,base+"&report=810697"),"775808");
 assert.ok(code.includes('if(location.hash!==routeHash)return;await historicalReport(p,signal,epoch,routeHash)'));
 console.log("Patched: three permitted exact link shapes, "+blocked+" refusals before any data request, and two captured-route checks.");
}
