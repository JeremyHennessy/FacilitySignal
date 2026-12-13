// Usage: node verify-commercial-criterion-coverage.mjs <published-pages tree> <baseline product.js> <candidate product.js>
import fs from "node:fs";
import path from "node:path";
import assert from "node:assert/strict";
import vm from "node:vm";
import {createHash, webcrypto} from "node:crypto";
const [root,basePath,afterPath]=process.argv.slice(2);
const appPath=afterPath||path.join(root,"product/product.js");
const bytes=rel=>fs.readFileSync(path.join(root,rel));
const raw=rel=>JSON.parse(bytes(rel));
const hash=input=>createHash("sha256").update(input).digest("hex");
class Thing {
 constructor(tag,data=""){this.tag=tag;this.data=data;this.k=[];this.attrs={};this.events={};this.dataset={};this.classList={add(){},remove(){}};}
 append(...a){this.k.push(...a);}
 set textContent(v){this.data=String(v);this.k=[];}
 get textContent(){return this.data+this.k.map(n=>n.textContent).join("");}
 setAttribute(k,v){this.attrs[k]=String(v);}
 getAttribute(k){return this.attrs[k];}
 addEventListener(k,f){this.events[k]=f;}
 click(){this.events.click?.();}
 remove(){}
 querySelector(name){return this.find(t=>t.tag===name);}
 find(fn){return this.all(fn)[0];}
 all(fn){return [...(fn(this)?[this]:[]),...this.k.flatMap(n=>n instanceof Thing?n.all(fn):[])];}
}
const cap=x=>/^\d+$/.test(String(x??"").trim())&&Number.isSafeInteger(Number(x))?Number(x):null;
const inputs=Object.fromEntries(["hospital","nursing","dialysis","home-health","long-term-hospital"].map(s=>[s,raw("web/public-directory/"+s+".json")]));
const hha=raw("web/hha-service-evidence.json"),inst=raw("web/institutional-evidence.json"),fire=raw("web/nursing-cycle1-fire-summary.json");
const providerKeys={"dialysis-water":"dialysis","fire-protection":"nursing","hospital-emergency":"hospital","community-health":"home-health","property-nursing":"nursing","ltch-infrastructure":"long-term-hospital","hospital-market":"hospital"};
const nationalExpected={
 "dialysis-water":[6959,512,0],"fire-protection":[12177,2506,3],"hospital-emergency":[4501,934,0],"community-health":[10208,34,2167]
};
const states=(c,r)=>{
 if(c==="fire-protection"){const v=fire.records[r.ccn];return v===null||v===undefined?2:v===0?1:0;}
 if(c==="community-health"){const v=hha.records[r.state+":"+r.ccn]["Nursing Care"];return v==="yes"?0:v==="no"?1:2;}
 const w=c==="hospital-emergency"?0:c==="dialysis-water"?2:-1;
 if(w<0)return 3;
 const p=inst.sources[providerKeys[c]];
 const v=p.recordsByKey.get(r.state+":"+r.ccn)?.[w+2];return v==="reported_yes"?0:v==="reported_no"?1:2;
};
for(const s of ["hospital","dialysis"])inst.sources[s].recordsByKey=new Map(inst.sources[s].records.map(r=>[r[1]+":"+r[0],r]));
const q0=inputs["home-health"].records.find(r=>states("community-health",r)===2);
const z0=inputs.nursing.records.find(r=>states("fire-protection",r)===1);
const f0=inputs.nursing.records.find(r=>states("fire-protection",r)===2);
assert(q0&&z0&&f0);
const cases=[...Object.keys(providerKeys).map(context=>({context})),
 {context:"fire-protection",state:z0.state,q:z0.ccn},{context:"fire-protection",state:f0.state,q:f0.ccn},
 {context:"community-health",state:q0.state,q:q0.ccn},{context:"dialysis-water",state:"CA",min:"20"},
 {context:"property-nursing",state:"AZ",q:"035070"},{context:"hospital-market",q:"no-such-facility-326641"}];
const marks=new Map();
function setup(script){
 const app=new Thing("main"),blob=[],errors=[],document={getElementById:()=>app,createElement:t=>new Thing(t),createTextNode:t=>new Thing("#text",String(t)),body:new Thing("body")};
 class U extends URL {static createObjectURL(b){blob.push(b);return "blob:https://local.invalid/test";}static revokeObjectURL(){}}
 const ctx=vm.createContext({Node:Thing,document,Intl,URL:U,URLSearchParams,TextDecoder,crypto:webcrypto,AbortController,Blob,setTimeout(){},location:{hash:"#commercial"},fetch:async rel=>{
  const name=new U(rel,"https://local.invalid/product/").pathname.slice(1);
  try{const a=bytes(name);marks.set(name,hash(a));return {ok:true,arrayBuffer:async()=>a.buffer.slice(a.byteOffset,a.byteOffset+a.byteLength)};}catch(e){errors.push(name);return {ok:false};}
 }});
 const text=fs.readFileSync(script,"utf-8"),i=text.lastIndexOf('window.addEventListener("hashchange"');
 assert(i>0);vm.runInContext(text.slice(0,i),ctx);
 return {ctx,app,blob,errors};
}
const fmt=x=>new Intl.NumberFormat("en-US").format(x);
function facts(app,label){return app.all(n=>n.tag==="div"&&n.k[0]?.tag==="dt"&&n.k[0].textContent===label).map(n=>n.k[1]?.textContent);}
async function one(s,p){
 s.app.k=[];s.blob.length=0;
 assert.equal(vm.runInContext("typeof commercialResearch",s.ctx),"function");
 s.ctx.P=p;
 await vm.runInContext("(async()=>{const c=new AbortController();if(!baseline)baseline=await start(c.signal);await commercialResearch(P,c.signal,serial)})()",s.ctx);
 const btn=s.app.find(n=>n.tag==="button"&&n.textContent==="Export matching evidence");
 if(!btn)throw Error("commercial export control missing");
 const blob=btn.disabled?"":(btn.events.click(),await s.blob.at(-1).text());
 const jurisdiction=s.app.find(n=>n.tag==="table"&&n.textContent.includes("Reported jurisdiction"));
 const emptyJurisdiction=s.app.all(n=>n.tag==="p"&&n.textContent==="No matching source records to group by jurisdiction.").length;
 return {blob,dis:btn.disabled,jurisdiction,emptyJurisdiction,match:facts(s.app,"Matching source records")[0],before:facts(s.app,"Before evidence criterion")[0],labels:label=>facts(s.app,label)};
}
const old=setup(basePath),after=setup(appPath);
let emptyJurisdictionStates=0,preservedJurisdictionTables=0;
for(const p of cases){
 const [u,v]=await Promise.all([one(old,p),one(after,p)]);
 assert.equal(v.blob,u.blob);assert.equal(v.dis,u.dis);
 assert.equal(v.match,u.match);assert.equal(v.before,u.before);
 assert.ok(u.jurisdiction&&!u.emptyJurisdiction,"baseline shows the table regardless of cohort size");
 if(v.dis){assert.ok(!v.jurisdiction);assert.equal(v.emptyJurisdiction,1);emptyJurisdictionStates++;}
 else{assert.ok(v.jurisdiction);assert.equal(v.emptyJurisdiction,0);preservedJurisdictionTables++;}
 assert.deepEqual(u.labels("Missing or unknown"),[]);
 const s=providerKeys[p.context],rows=inputs[s].records.filter(r=>(!p.q||r.ccn.toLowerCase()===p.q.toLowerCase()||r.name.toLowerCase().includes(p.q.toLowerCase()))&&(!p.state||p.state===r.state)&&(!p.min||cap(r.capacity)!==null&&cap(r.capacity)>=+p.min)),counts=[0,0,0,0];
 for(const r of rows)counts[states(p.context,r)]++;
 assert.equal(v.match,fmt(counts[0]+counts[3]));assert.equal(v.before,fmt(rows.length));
 const contextNational=(!p.q&&!p.state&&!p.min)&&nationalExpected[p.context];if(contextNational)assert.deepEqual(counts.slice(0,3),contextNational);
 if(nationalExpected[p.context]){
  assert.deepEqual(v.labels("Meets the reported criterion"),[fmt(counts[0])]);
  assert.deepEqual(v.labels(p.context==="fire-protection"?"Reported zero in this cycle":"Reported no"),[fmt(counts[1])]);
  assert.deepEqual(v.labels("Missing or unknown"),[fmt(counts[2])]);
  if(p.context==="fire-protection")assert.deepEqual(v.labels("CMS processing date"),["2026-10-01"]);
 }else{
  assert.deepEqual(v.labels("Criteria evidence"),["Provider category only"]);
  assert.deepEqual(v.labels("No facility-specific criterion applied"),[fmt(counts[3])]);
 }
 if(s==="dialysis"||s==="nursing"||s==="long-term-hospital")assert.deepEqual(v.labels("Matched records with reported capacity"),[fmt(rows.filter(r=>[0,3].includes(states(p.context,r))&&cap(r.capacity)!==null).length)+" of "+fmt(counts[0]+counts[3])]);
}
assert.deepEqual(old.errors,[]);assert.deepEqual(after.errors,[]);
console.log(JSON.stringify({passed:cases.length,unchangedCsvAndCohort:cases.length,pinnedRequests:marks.size,emptyJurisdictionStates,preservedJurisdictionTables,nationalExpected,nursingZero:[z0.state,z0.ccn],nursingUnknown:[f0.state,f0.ccn],hhaUnknown:[q0.state,q0.ccn]}));
