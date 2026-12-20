import fs from "node:fs";
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
const [appFile,root]=process.argv.slice(2),code=fs.readFileSync(appFile,"utf8");new Function(code);
let checks=0;const eq=(a,b)=>{assert.deepEqual(a,b);checks++}, ok=x=>{assert.ok(x);checks++};
function slice(a,b){const i=code.indexOf(a),j=code.indexOf(b,i+a.length);assert(i>=0&&j>i);return code.slice(i,j)}
const line=a=>slice(a,"\n");
const read=(name,sha)=>{const x=fs.readFileSync(root+"/"+name);eq(createHash("sha256").update(x).digest("hex"),sha);return JSON.parse(x)};
const hospitalManifest=read("hospital-manifest.json","abf49ff108e06e7444fe8184d7137586866ee6e8f75e9a91a8f418a8cdfb149d");
const nursingManifest=read("nursing-manifest.json","509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948");
const c={
 hospital:read("hospital.json","48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5").records,
 nursing:read("snf.json","fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f").records
};
const manifest={hospital:hospitalManifest,nursing:nursingManifest};
const shards={hospital:{},nursing:{}};
for(const source in shards)for(const p of fs.readdirSync(root).filter(x=>x.startsWith(source+"-AZ-"))){
 const k=p.slice(source.length+1,-5),pin=manifest[source].shards[k];shards[source][k]=read(p,pin.sha256);
}
const out=[], rows=[], exports=[], other=[];
const location=new URL("https://jeremyhennessy.github.io/FacilitySignal/product/?utm_source=review#fiscal-evidence?source=hospital");
function bucket(ccn,state){return state+"-"+[...ccn].reduce((a,x)=>a+x.charCodeAt(0),0)%8}
const payload=(r)=>{const x=shards[r.source][bucket(r.ccn,r.state)]?.records[r.ccn];return r.source==="hospital"?{record:x||null}:{records:x};};
const env={URL,URLSearchParams,location,serial:1,need:(x,m)=>assert(x,m),n:String,sourceLabel:String,app:{append:x=>out.push(x)},
 panel:(name,...parts)=>({name,parts,dataset:{},append(...xs){parts.push(...xs)},querySelector(){return {remove(){}}}}),
 node:(...x)=>x,namedTable:(...x)=>(rows.push(x),x),link:(label,href)=>({label,href}),button:(label,act)=>{other.push({label,act});return label},
 providerLink:r=>r.ccn,reportLink:(r,x)=>x.report_key,csv:(name,data)=>exports.push({name,data}),
 hospitalQcor:async (ccn,state)=>{if(ccn==="000001")throw Error("fixture source unavailable");return payload({source:"hospital",ccn,state})},
 loadNursingRegulatory:async r=>payload(r)
};
const snippets=[
 "const historicalPins=","const hospitalQcorPin=","const nursingRegulatoryPin=","const nursingCitationFamilies=","function fiscalDate(","function route(view"
].map(line);
snippets.push(slice("function periodSurveyRows(","async function appendHospitalPeriodSurveys("),
 slice("function hospitalReportedSurveyGroups(","function renderHospitalQcor("),
 slice("function nursingPeriodRows(","function nursingPeriodPanel("),
 slice("function fiscalRegulatorySummary(","function publicFiscalEdition("));
const f=new Function(...Object.keys(env),snippets.join("\n")+"\nreturn {fiscalRegulatorySummary,fiscalRegulatoryHref,publicFiscalRegulatoryPanel};")(...Object.values(env));
const dates=(x,i,row)=>typeof row[i]==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(row[i])&&row[i]>=x.period_begin&&row[i]<=x.period_end;
const counts={hospital:0,nursing:0},examples={};
function item(x,s){return {provider:{source:s,ccn:x.ccn,state:x.state,release:manifest[s].release||"2026-11-12"},report:x}}
for(const s of ["hospital","nursing"])for(const x of c[s]){
 const r=item(x,s).provider,k=bucket(r.ccn,r.state);if(!shards[s][k])continue;
 const raw=shards[s][k].records[r.ccn],got=f.fiscalRegulatorySummary(s,x,payload(r));
 if(s==="hospital"){
  if(!raw){eq(got.status,"no_retained_source_record");eq(got.counts,[null,null,null,null]);}
  else if(JSON.stringify(raw.directory_sources)!=='["hospital"]'){eq(got.status,"ambiguous_directory_association");eq(got.counts,[null,null,null,null]);}
  else{
   const obs=raw.rows.filter(t=>dates(x,2,t)),K=obs.filter(y=>y[1]).map(y=>JSON.stringify([y[1],y[2]]));
   eq(got.counts,[new Set(K).size,obs.filter(y=>y[7]==="tag").length,obs.filter(y=>y[7]==="memo").length,obs.length-K.length]);
   eq(got.status,obs.length?"rows_in_period":"no_rows_in_period");
   if(got.latest){const row=obs.find(y=>y[0]===got.latest.ordinal);ok(!!row);eq(row[7],got.latest.kind);eq(got.latest.date,[...obs.map(x=>x[2])].sort().at(-1));}
  }
 }else{
  const [h,v]=["health_citations","fire_citations"].map(k=>raw[k].filter(t=>dates(x,0,t)));
  eq(got.counts,[h.length,v.length]);eq(got.status,h.length+v.length?"rows_in_period":"no_rows_in_period");
  if(got.latest){const v=raw[got.latest.family][got.latest.position-1];ok(dates(x,0,v));eq(v[2],got.latest.tag);}
 }
 counts[s]++;
 if(["817798","817892","808934","1421179","1419743","1421187"].includes(x.report_key))examples[x.report_key]=got;
}
eq(examples["817798"].counts,[0,0,0,0]);eq(examples["817892"].counts,[1,0,1,0]);eq(examples["817892"].latest.ordinal,7343);
eq(examples["808934"].counts.slice(1,3),[3,1]);
eq(examples["1421179"].counts,[8,4]);eq(examples["1419743"].counts,[0,0]);eq(examples["1421187"].latest.date,"2024-12-31");
const back="#fiscal-evidence?source=hospital&edition=fixture&reports=fixture", h=c.hospital.filter(x=>["817798","817892"].includes(x.report_key)).map(x=>item(x,"hospital"));
await f.publicFiscalRegulatoryPanel(h,"hospital",new AbortController().signal,1,back);eq(out.at(-1).dataset.ready,"true");
eq(rows.at(-1)[3].length,2);ok(rows.at(-1)[3].some(r=>r.at(-1)?.label==="Memo row 7343 · 2025-01-07"));
other.at(-1).act();const matrix=exports.at(-1).data;eq(matrix.length,3);
const named=matrix[0],find=k=>named.indexOf(k);const memo=matrix.slice(1).find(r=>r[find("report_key")]==="817892");
const href=new URL(memo[find("latest_exact_row")]);eq(href.search,"");
const qp=new URLSearchParams(href.hash.split("?")[1]);eq(qp.get("ordinal"),"7343");eq(qp.get("fiscal_return"),back);
const fail={provider:{...h[0].provider,ccn:"000001"},report:h[0].report};await f.publicFiscalRegulatoryPanel([fail],"hospital",new AbortController().signal,1,back);
eq(rows.at(-1)[3][0].slice(2),["Source not verified","Not established","Not established","Not established","Not established","No in-period row available"]);
const i=rows.length,controller=new AbortController();controller.abort();await f.publicFiscalRegulatoryPanel(h,"hospital",controller.signal,1,back);eq(rows.length,i);
const ambiguous=f.fiscalRegulatorySummary("hospital",h[0].report,{record:{directory_sources:["hospital","cah"],rows:[]}});
eq(ambiguous.counts,[null,null,null,null]);eq(ambiguous.status,"ambiguous_directory_association");
const sr=item(c.nursing.find(r=>r.report_key==="1421179"),"nursing");
const exact=f.fiscalRegulatoryHref(sr.provider,sr.report,examples["1421179"].latest,back);
const qs=new URLSearchParams(exact.split("?")[1]);
eq(qs.get("position"),String(examples["1421179"].latest.position));eq(qs.get("fiscal_report"),"1421179");eq(qs.get("ccn"),"035070");
console.log(JSON.stringify({checks,counts,examples}));
