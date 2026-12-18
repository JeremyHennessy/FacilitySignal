import assert from "node:assert/strict";
import fs from "node:fs";
import crypto from "node:crypto";
const root=process.argv[2];
const paths={code:"product/product.js",manifest:"web/cms-qcor-clia/manifest.json"};
const read=x=>fs.readFileSync(root+"/"+x),hash=x=>crypto.createHash("sha256").update(x).digest("hex");
const code=read(paths.code);
assert.equal(hash(code),"70a389f05de69e97487912fa7eeff8de55a2ec55299b7e17cee82125bf07ad7c");
const manifest=JSON.parse(read(paths.manifest));
let focused=null;
function node(tagName){return {tagName,kids:[],attrs:{},textContent:"",append(...xs){this.kids.push(...xs)},setAttribute(k,v){this.attrs[k]=v},focus(){focused=this},addEventListener(k,f){this[k+"Handler"]=f},remove(){this.removed=true}}}
const doc={getElementById:()=>null,createElement:node};
const boot='window.addEventListener("hashchange"';
assert.equal(code.toString().split(boot).length,2);
const makeApi=new Function("document",code.toString().split(boot)[0]+';return {cliaEarlierTagPanel,systemTopics,systemFilters,systemMatches};');
const api=makeApi(doc);
const property={"backup_water_supply":["F0922"],"electrical":["K0911","K0919"],"emergency_power":["E0041","K0918"],"essential_equipment":["F0908"],"fire_alarm":["K0341","K0342","K0343","K0345","K0346"],"heating_and_ventilation":["K0521","F0923"],"medical_gas":["K0907","K0922","K0923"],"sprinkler":["K0351","K0352","K0353","K0354"],"fire_protection":["K0344","K0347","K0355","K0400"],"smoke_barriers":["K0362","K0363","K0371","K0372","K0374","K0379","K0761","K0771"],"mechanical":["K0522","K0523","K0781","K0900","K0901"],"elevators":["K0531","K0532"],"electrical_testing":["K0511","K0912","K0914","K0917","K0920","K0921"],"critical_power":["F0906","K0915","K0916"],"medical_supply":["K0902","K0904","K0905","K0906","K0908","K0909","K0910","K0926","K0927","K0929","K0930"],"medical_equipment":["F0907","F0909","F0919","K0924","K0928"],"construction":["K0311","K0321","K0324","K0541","K0791"]};
assert.deepEqual(Object.fromEntries(Object.entries(api.systemTopics).map(([k,v])=>[k,v[1]])),property);
const row=(tag)=>["2026-01-05",null,tag,"A",null,null,null,null];
const nursing={health_citations:[row("F0880"),row("F0923")],fire_citations:[row("K0521")]};
for(const topic of Object.keys(property)){
 const f=api.systemFilters({context:"nursing-systems",state:"AZ",topic},new Set(["AZ"]));
 assert.ok(api.systemMatches(nursing,f).every(x=>x.row[2]!=="F0880"));
 assert.throws(()=>api.systemFilters({context:"nursing-systems",state:"AZ",topic,tag:"F0880"},new Set(["AZ"])));
}
const infection=api.systemFilters({context:"nursing-systems",state:"AZ",topic:"infection_control",tag:"F0880"},new Set(["AZ"]));
assert.deepEqual(api.systemMatches(nursing,infection).map(x=>x.row[2]),["F0880"]);
function all(x,tag){return x.removed?[]:[...(x.tagName===tag?[x]:[]),...x.kids.flatMap(y=>all(y,tag))]}
let anchors=0,links=0,max=0,activations=0;
for(const state of Object.keys(manifest.shards)){
 const bytes=read("web/cms-qcor-clia/shards/"+state+".json");
 assert.equal(hash(bytes),manifest.shards[state].sha256);
 const rows=JSON.parse(bytes).rows,labs=new Map();
 for(const row of rows) {
  if(row[6]!==state||row[7]!=="qualified_postal_code")continue;
  if(!labs.has(row[1]))labs.set(row[1],[]);
  labs.get(row[1]).push(row);
 }
 for(const [clia,history] of labs){
  const groups=new Map();
  for(const row of history){
   const key=JSON.stringify([row[2],row[3]]);
   if(!groups.has(key))groups.set(key,[]);
   groups.get(key).push(row);
  }
  for(const [key,group] of groups){
   const [event,date]=JSON.parse(key),ref={state,clia,event,date,edition:manifest.source.source_sha256};
   const tags=new Set(group.filter(r=>r[5]==="nonmemo_tag").map(r=>r[4]).filter(Boolean));
   const expected=history.filter(r=>r[3]<date&&r[5]==="nonmemo_tag"&&tags.has(r[4])).sort((a,b)=>b[3].localeCompare(a[3])||a[0]-b[0]);
   if(expected.length<=12)continue;
   const panel=api.cliaEarlierTagPanel(manifest,ref,group,history), more=all(panel,"button").find(x=>x.textContent==="Show older matching observations");
   let shown=12;assert.equal(all(panel,"a").length,shown);
   while(shown<expected.length){
    more.clickHandler();activations++;
    const seq=all(panel,"a");assert.equal(focused,seq[shown]);
    shown=Math.min(shown+12,expected.length);assert.equal(seq.length,shown);
   }
   assert.equal(all(panel,"button").length,1);
   assert.ok(all(panel,"p").some(x=>x.attrs.role==="status"&&x.textContent==="Showing "+shown+" of "+shown+" matching observations."));
   for(const [i,a] of all(panel,"a").entries()){
    const row=expected[i],url=new URL(a.href,"https://example.com");
    const [route,qs]=url.hash.split("?");
    assert.equal(route,"#clia-regulatory");
    assert.deepEqual(Object.fromEntries(new URLSearchParams(qs)),{...ref,event:row[2],date:row[3]});
    assert.ok(a.attrs["aria-label"].endsWith("source row "+row[0]));
   }
   anchors++;links+=shown;max=Math.max(max,shown);
  }
 }
}
assert.equal(anchors,165);
assert.equal(max,51);
console.log(JSON.stringify({anchors,links,max,activations,propertyGroups:17,propertyTags:69,clinicalControl:"F0880"}));
