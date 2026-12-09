import fs from "node:fs";
import assert from "node:assert/strict";
import vm from "node:vm";
const js=fs.readFileSync(process.argv[2]||"product/product.js","utf8");
const date=js.split("\n").find(x=>x.startsWith("function fiscalDate("));
const hull=js.split('const hospitalTimelineKinds=')[1]?.split('async function appendHospitalObservationTimeline(')[0];
assert(date&&hull);
const {state,links}=vm.runInNewContext(date+"\nconst hospitalTimelineKinds="+hull+"\n;({state:hospitalTimelineState,links:hospitalTimelineRouteState})");
let n=0;
for(const cat of ["hospital","ltch","reh"])for(const s of ["all","hospital-qcor","emtala-qcor","hpt-enforcement","cah-enriched"])for(const k of ["all","Survey memo","Deficiency-tag observation","EMTALA finding observation","Enforcement action"])for(const d of ["all","known","unknown"]){
 const s0=state({timeline_source:s,timeline_kind:k,timeline_dates:d,timeline_from:"2024-02-29",timeline_to:"2024-03-01",timeline_q:"  X&=/z ?  ",timeline_page:"27"},cat);
 if(s==="cah-enriched"&&cat!=="hospital")assert.match(s0.error,/No supported/);
 else {
  assert.equal(s0.error,"");assert.equal(s0.source,s);assert.equal(s0.kind,k);assert.equal(s0.dates,d);
  assert.equal(s0.from,"2024-02-29");assert.equal(s0.to,"2024-03-01");assert.equal(s0.q,"X&=/z ?");assert.equal(s0.page,27);
  const p=Object.fromEntries(Object.entries(links(s0)).map(([k,v])=>[k,String(v)]));
  assert.deepEqual(state(p,cat),s0);
 }
 n++;
}
for(const [p,msg] of [
 [{timeline_source:"homepage"},/No supported/],
 [{timeline_kind:"__proto__"},/No supported/],
 [{timeline_dates:"maybe"},/No supported/],
 [{timeline_from:"2025-02-29"},/valid observation date/],
 [{timeline_to:"2024-04-31"},/valid observation date/],
 [{timeline_from:"2024-04-03",timeline_to:"2024-04-01"},/valid observation date/],
 [{timeline_from:"not-a-date"},/valid observation date/]
]){assert.match(state(p,"hospital").error,msg);n++}
const def=state({timeline_page:"999999999",timeline_q:"a".repeat(150)},"hospital");
assert.equal(def.page,1);assert.equal(def.q.length,100);assert.equal(links(def).timeline_focus,1);
console.log(JSON.stringify({status:"PASS",cases:n+1}));
