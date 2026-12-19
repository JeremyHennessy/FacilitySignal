// Run: node scripts/test_dialysis_registry_bundle.cjs ROOT PRODUCT_JS
// ROOT points at the extracted accepted Pages files. No network or source writes.
"use strict";
const {readFileSync}=require("node:fs"),{resolve}=require("node:path"),{webcrypto,createHash}=require("node:crypto"),vm=require("node:vm"),assert=require("node:assert/strict");
const root=process.argv[2], product=process.argv[3], src=readFileSync(product,"utf8");
const end=src.lastIndexOf('window.addEventListener("hashchange"');
assert(end>0);
const cache=new Map();
function bytes(p){if(!cache.has(p))cache.set(p,readFileSync(resolve(root,p)));return cache.get(p);}
function json(p){return JSON.parse(bytes(p));}
const context=vm.createContext({document:{getElementById:()=>({})},Intl,URL,TextDecoder,crypto:webcrypto,AbortController,fetch:async url=>{
 const p=new URL(url,"https://fixture.invalid/product/").pathname.slice(1), b=bytes(p);
 return {ok:true,arrayBuffer:async()=>b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength)};
}});
vm.runInContext(src.slice(0,end)+
 'globalThis.fixture={dialysisServices,loadCertification,dialysisRegistryEvidenceRows,dialysisDossierEvidenceRows,seed:jurisdictions=>{baseline={manifest:{jurisdictions}}}};',context);
const api=context.fixture, d=json("web/public-directory/dialysis.json"), m=json("web/cms-certification/manifest.json");
const svc=json("web/dialysis-service-evidence.json").records,pd=json("web/dialysis-home-pd-evidence.json").records;
api.seed([...new Set(d.records.map(x=>x.state))]);
const sig=new AbortController().signal;
const digest=x=>createHash("sha256").update(x).digest("hex");
const same=(a,b)=>assert.equal(JSON.stringify(a),JSON.stringify(b));
(async()=>{
 const data=await api.dialysisServices(sig), totals={qualified:0,paired:0,noItem:0,otherAssociation:0,fields:0,negative:0}, states=new Set(); let sample, unlinked;
 for(const r of data.rows){
  if(!Object.hasOwn(svc,r.ccn)){unlinked??=r;continue;} totals.qualified++;
  const b="iqies-"+String([...r.ccn].reduce((a,c)=>a+c.charCodeAt(0),0)%128).padStart(3,"0");
  let expected=null;
  if(m.shards[b]){
   const file="web/cms-certification/shards/"+b+".json";
   assert.equal(digest(bytes(file)),m.shards[b].sha256);
   expected=json(file).records[r.ccn]??null;
  }
  const result=await api.loadCertification("iqies",r.ccn,sig);
  same(result.item,expected);
  const sheet=api.dialysisRegistryEvidenceRows(data,r,result);
  if(!expected){assert.equal(sheet,null);totals.noItem++;continue;}
  const [one,...extra]=expected.directory_candidates;
  if(!one||extra.length||one.join("|").split("|").slice(0,3).join("|")!==["dialysis",r.state,"same_state"].join("|")){
   assert.equal(sheet,null);totals.otherAssociation++;continue;
  }
  assert(sheet);totals.paired++;states.add(r.state);sample??={r,result,sheet};
  const orig=api.dialysisDossierEvidenceRows(data,r);
  assert(sheet.every(row=>row.length===17));assert.equal(sheet.length,18);
  for(let i=1;i<=5;i++){
   const row=sheet[i], key=row[14]; const v=i===5?{state:pd[r.ccn]}:svc[r.ccn][key];
   assert.equal(row[15],v.state);
   assert.equal(row[16],v.state==="reported_count"?v.count:v.state==="reported_yes"?"yes":v.state==="reported_no"?"no":"");
   same([...row.slice(1,12),...row.slice(14)],orig[i]);totals.fields++;
  }
  for(let i=1;i<expected.record.length;i++){
   const row=sheet[i+5],value=expected.record[i];
   assert.equal(row[13],expected.record[0]);assert.equal(row[14],m.sources.iqies.fields[i]);
   assert.equal(row[15],value===null?"not_available":"reported_literal");assert.equal(row[16],value??"");totals.fields++;
  }
 }
 assert(totals.paired>0);assert.equal(totals.qualified,2194);
 const {r,result}=sample,item=result.item,pair=item.directory_candidates[0];
 const bad=[undefined,{...result,item:null},{...result,source:{...result.source,period:"different"}},
  {...result,source:{...result.source,source_sha256:"different"}},
  {...result,item:{...item,directory_candidates:[pair,pair]}},
  {...result,item:{...item,directory_candidates:[["dialysis","ZZ","same_state",null,null,null]]}},
  {...result,item:{...item,directory_candidates:[["nursing",r.state,"same_state",null,null,null]]}},
  {...result,item:{...item,record:[item.record[0],item.record[1],"20",...item.record.slice(3)]}}];
 for(const entry of bad){assert.equal(api.dialysisRegistryEvidenceRows(data,r,entry),null);totals.negative++;}
 assert.equal(api.dialysisRegistryEvidenceRows(data,unlinked,result),null);totals.negative++;
 assert.throws(()=>api.dialysisRegistryEvidenceRows(data,{...r,release:"1999-01-01"},result),/identity not verified/);totals.negative++;
 const noPd=api.dialysisRegistryEvidenceRows({...data,pd:null},r,result);
 assert.equal(noPd[5][15],"unavailable");assert.equal(noPd[5][11],"");assert.equal(noPd[5][16],"");
 same(noPd.slice(6),sample.sheet.slice(6));totals.negative++;
 console.log(JSON.stringify({...totals,jurisdictions:states.size,sample:{ccn:r.ccn,state:r.state,registry_ordinal:item.record[0]}}));
})().catch(e=>{console.error(e);process.exitCode=1;});
