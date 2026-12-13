// Run: node tests/check_nursing_fire_reference_20261213.mjs [--source]
import assert from "node:assert/strict";
import fs from "node:fs";
import {createHash} from "node:crypto";
import vm from "node:vm";
const read=p=>fs.readFileSync(new URL("../"+p,import.meta.url),"utf8");
const appSrc=read("product/product.js"),receipt=JSON.parse(read("research/nursing_fire_reference_candidate_20261213.json"));
const pin=receipt.manifest_sha256,family="fire_citations",edition=receipt.source_release;
const row=(tag,date="2023-10-05",category=tag.startsWith("E")?"Emergency Preparedness Deficiencies":"Gas, Vacuum, and Electrical Systems Deficiencies",type="Fire Safety")=>[date,type,tag,category,"Sample generic published wording","D","Sample wording","sample_evidence","2023-11-03","on_or_before_release"];
const k=row("K0918"), e=row("E0041"), listed=[k,e,row("K0918","2023-10-06"),row("E0041","2023-10-06"),row("K0353"),row("K0001")];
const r={source:"nursing",state:"CA",ccn:"555027",name:"Synthetic fixture, not a facility claim"};
let exports=[],calls=0, checks=0;
const ok=(a,b,m)=>{assert.deepEqual(JSON.parse(JSON.stringify(a)),b,m);checks++};
const make=tag=>({tag,children:[],append(...items){this.children.push(...items)},toJSON(){return {tag:this.tag,children:this.children,id:this.id,href:this.href,textContent:this.textContent}}});
const app=make("app"),need=(v,m)=>{if(!v)throw Error(m)};
const doc={createElement:make};
const line=n=>{const v=appSrc.split("\n").find(l=>l.startsWith("function "+n+"("));assert(v,n);return v;};
const slice=(start,end)=>{const i=appSrc.indexOf(start),j=appSrc.indexOf(end,i+start.length);assert(i>=0&&j>i,start);return appSrc.slice(i,j)};
const blocks=[...["node","add","link","route","panel","facts","fiscalDate"].map(line),
 slice("function nursingFindingCarry(","// CMS State Operations Manual, chapter 7"),
 slice("const nursingFireReferenceDocs=","const hospitalQcorPin=")];
const ctx=vm.createContext({document:doc,URLSearchParams,need,display:String,app,serial:1,
 nursingRegulatoryPin:pin,baseline:{manifest:{jurisdictions:["CA","NY"]}},
 directory:async()=>[r],loadNursingRegulatory:async()=>{calls++;return {records:{fire_citations:listed,health_citations:[row("F0761")]},manifest:{release:edition}}},
 nursingFindingContextState:()=>null,nursingCorrectionFilter:()=>"",nursingCitationDateBound:()=>"",nursingSeverityFilter:()=>"",
 nursingRegulatorySources:{fire_citations:["ifjz-ge4w",null,"exact_ccn_state",null,receipt.source_fields],health_citations:["health-test",null,"exact_ccn_state",null,receipt.source_fields]},
 nursingRegulatoryLabels:{fire_citations:"Fire safety",health_citations:"Health"},
 nursingRegulatoryLinks:{exact_ccn_state:"Exact"},
 regulatoryCell:(_,v)=>v,pagehead:(...x)=>Object.assign(make("h1"),{textContent:x.join(" ")}),
 nursingEvidenceSaveActions:()=>null,nursingScopeSeverityNote:()=>null,nursingRelatedCitationPanel:()=>null,
 csv:(filename,rows)=>exports.push({filename,rows}),button:(name,click)=>Object.assign(make("button"),{textContent:name,click})
});
vm.runInContext(blocks.join("\n")+"\nthis.api={nursingFireReference,nursingFirePowerCompanions,nursingFindingDetail};",ctx);
const a=ctx.api,ref=(family,row)=>a.nursingFireReference(family,row);
for(const [tag,x] of Object.entries(receipt.reference_pages)){
 const y=ref(family,row(tag));ok([y.tag,y.refTag,y.kind,y.page],[tag,x.tag,x.kind,x.page],"exact typed edition and page");
}
for(const [f,rr] of [["health_citations",k],[family,row("K918")],[family,row("E0918")],[family,row("E0041",undefined,"Smoke Deficiencies")],[family,row("K0918",undefined,"Emergency Preparedness Deficiencies")],[family,row("K0918",undefined,undefined,"Health")],[family,null],[family,[]]])ok(ref(f,rr),null);
ok(a.nursingFirePowerCompanions(family,listed,1),[{position:2,tag:"E0041"}]);
ok(a.nursingFirePowerCompanions(family,listed,2),[{position:1,tag:"K0918"}]);
ok(a.nursingFirePowerCompanions(family,listed,5),[]);
ok(a.nursingFirePowerCompanions(family,[row("K0918","2023-02-30"),row("E0041","2023-02-30")],1),[]);
const labels=(n,tid)=>[...(n.tag===tid?[n]:[]),...n.children.flatMap(c=>labels(c,tid))];
const p={state:"CA",ccn:"555027",family,edition,pack:pin,position:"1",saved_tag:"K0918",q:"original filter",date_mode:"survey",date_ref:"2023-10-05"};
await a.nursingFindingDetail(p,{aborted:false},1);
ok(app.children.filter(x=>x.id).map(x=>x.id),["nursing-finding-record","nursing-fire-reference","nursing-finding-correction","nursing-finding-provenance"]);
const card=app.children.find(x=>x.id==="nursing-fire-reference");
const lk=labels(card,"a");
ok(lk.length,1);
const parsed=new URLSearchParams(lk[0].href.split("?")[1]);ok([parsed.get("ccn"),parsed.get("state"),parsed.get("position"),parsed.get("saved_tag"),parsed.get("q"),parsed.get("date_ref")],["555027","CA","2","E0041","original filter","2023-10-05"]);
ok(JSON.stringify(card).includes("Same provider and reported date only"),true);
ok(JSON.stringify(card).includes("Health Care Facilities Code / electrical systems"),true);
const exact=app.children.find(x=>x.id==="nursing-finding-provenance");labels(exact,"button")[0].click();
ok(exports[0].rows[1],[family,"ifjz-ge4w",edition,"555027","CA","exact_ccn_state",1,pin,...k]);
ok(exports[0].rows[0].length,18);
app.children.length=0;await a.nursingFindingDetail(Object.fromEntries(parsed),{aborted:false},1);
const reverse=labels(app.children.find(x=>x.id==="nursing-fire-reference"),"a");
ok(new URLSearchParams(reverse[0].href.split("?")[1]).get("saved_tag"),"K0918");
await assert.rejects(a.nursingFindingDetail({...p,position:"2"},{aborted:false},1),/no longer matches/);
await assert.rejects(a.nursingFindingDetail({...p,pack:"0".repeat(64)},{aborted:false},1),/edition is unavailable/);
await assert.rejects(a.nursingFindingDetail({...p,state:"NY"},{aborted:false},1),/Exact nursing provider/);checks+=3;
app.children.length=0;await a.nursingFindingDetail({...p,family:"health_citations",saved_tag:"F0761"},{aborted:false},1);
ok(app.children.some(x=>x.id==="nursing-fire-reference"),false);
if(process.argv.includes("--source")){
 const file="web/cms-nursing-regulatory/",manifestText=read(file+"manifest.json");
 const sha=s=>createHash("sha256").update(s,"utf8").digest("hex");
 ok(sha(manifestText),pin);const m=JSON.parse(manifestText),counts={};let total=0;
 for(const q of receipt.checked_shards){
  const csv=read(file+"shards/"+q.id+".json");ok(sha(csv),q.sha256);ok(q.sha256,m.shards[q.id].sha256);
  const rows=Object.values(JSON.parse(csv).records).flatMap(x=>x.fire_citations??[]);
  ok(rows.length,q.rows);total+=rows.length;
  for(const v of rows){const ref=a.nursingFireReference(family,v);if(ref)counts[ref.tag]=(counts[ref.tag]??0)+1}
 }
 ok(total,receipt.checked_observations);ok(counts,receipt.reference_counts);
 const f=receipt.same_date_fixture,x=JSON.parse(read(file+"shards/"+f.id+".json")).records[f.ccn].fire_citations;
 ok(x[f.k-1].slice(0,3),[f.date,"Fire Safety","K0918"]);
 ok(x[f.e-1].slice(0,3),[f.date,"Fire Safety","E0041"]);
 ok(a.nursingFirePowerCompanions(family,x,f.k).some(i=>i.position===f.e),true);
}
console.log("NURSING_FIRE_REFERENCE_PASS "+checks+" assertions; "+calls+" focused finding route loads");
