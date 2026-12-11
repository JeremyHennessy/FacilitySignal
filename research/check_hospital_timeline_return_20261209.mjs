import fs from "node:fs";
import assert from "node:assert/strict";
import vm from "node:vm";
const js=fs.readFileSync(process.argv[2]||"product/product.js","utf8");
const date=js.split("\n").find(x=>x.startsWith("function fiscalDate("));
const hull=js.split('const hospitalTimelineKinds=')[1]?.split('async function appendHospitalObservationTimeline(')[0];
assert(date&&hull);
function noticeLiteral(name){
 const literal=js.match(new RegExp("\\bconst "+name+'=("(?:[^"\\\\]|\\\\.)*");'));
 return literal?JSON.parse(literal[1]):null;
}
const noticeSource=noticeLiteral("hospitalNoticeTimelineSource");
const noticeKind=noticeLiteral("hospitalNoticeTimelineKind");
assert.equal(noticeSource===null,noticeKind===null,"both optional notice filter declarations must be present");
const notice=noticeSource===null?"":"const hospitalNoticeTimelineSource="+JSON.stringify(noticeSource)+",hospitalNoticeTimelineKind="+JSON.stringify(noticeKind)+";";
const {state,links}=vm.runInNewContext(date+"\n"+notice+"\nconst hospitalTimelineKinds="+hull+"\n;({state:hospitalTimelineState,links:hospitalTimelineRouteState})");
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
const result={status:"PASS",cases:n+1};
if(notice){
 assert.equal(noticeSource,"cms-legal-notice");
 assert.equal(noticeKind,"Historical legal notice");
 let noticeCases=0;
 for(const dates of ["all","known","unknown"])for(const q of ["","  CMS #204 & rescission  ","résumé, reported not effective"]){
  const p={timeline_source:noticeSource,timeline_kind:noticeKind,timeline_dates:dates,timeline_from:"2024-02-29",timeline_to:"2024-03-01",timeline_q:q,timeline_page:"2"};
  const exact=state(p,"hospital");
  assert.equal(exact.error,"");assert.equal(exact.source,noticeSource);assert.equal(exact.kind,noticeKind);
  assert.equal(exact.dates,dates);assert.equal(exact.from,p.timeline_from);assert.equal(exact.to,p.timeline_to);
  assert.equal(exact.q,q.trim());assert.equal(exact.page,2);
  const route=Object.fromEntries(Object.entries(links(exact)).map(([k,v])=>[k,String(v)]));
  assert.equal(route.timeline_focus,"1");assert.deepEqual(state(route,"hospital"),exact);
  noticeCases++;
 }
 for(const provider of ["ltch","reh"])for(const p of [{timeline_source:noticeSource},{timeline_kind:noticeKind},{timeline_source:noticeSource,timeline_kind:noticeKind}]){
  assert.match(state(p,provider).error,/No supported timeline filter/);noticeCases++;
 }
 result.hospitalNoticeCases=noticeCases;
}
console.log(JSON.stringify(result));
