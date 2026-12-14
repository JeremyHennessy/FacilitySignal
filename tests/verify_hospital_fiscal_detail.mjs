// Exercise the checked-in client functions on all fiscal keys and the actual FS-020 population.
import fs from "node:fs";
import crypto from "node:crypto";
import vm from "node:vm";
import assert from "node:assert/strict";
import path from "node:path";

const root=process.argv[2]||".";
function read(file,pin){
 const bytes=fs.readFileSync(path.join(root,"web",file));
 assert.equal(crypto.createHash("sha256").update(bytes).digest("hex"),pin);
 return JSON.parse(bytes)
}
const code=fs.readFileSync(path.join(root,"product/product.js"),"utf8");
const cut=(from,to)=>{const a=code.indexOf(from),b=code.indexOf(to,a);assert(a>=0&&b>a);return code.slice(a,b)};
const context={need:(ok,msg)=>assert(ok,msg),exactObjectKeys:(a,b)=>JSON.stringify(Object.keys(a).sort())===JSON.stringify([...b].sort())};
vm.createContext(context);
vm.runInContext(cut("function fiscalDate(v)","\n")+cut("const hospitalFiscalPin=","function hospitalAmountPanel(")+
 "\nthis.client={hospitalFiscalPin,hospitalDetailPin,fiscalMeasures,periodSurveyRows,validatedFiscalDetail,hospitalFinancialCSV};",context);
const ui=context.client;
const reports=read("hcris-capacity/hospital.json","48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5").records;
const manifest=read("cms-qcor-hospital/manifest.json","abf49ff108e06e7444fe8184d7137586866ee6e8f75e9a91a8f418a8cdfb149d");
const index=new Map(),original=new Map();
let total=0;
for(const [bucket,pin] of Object.entries(manifest.shards)){
 const shard=read("cms-qcor-hospital/shards/"+bucket+".json",pin.sha256);
 assert.equal(shard.bucket,bucket);
 for(const [ccn,r] of Object.entries(shard.records)){
  const key=bucket.slice(0,2)+":"+ccn;
  assert(!index.has(key));index.set(key,r);total+=r.rows.length
 }
}
assert.equal(total,284391);
const observations=new Set(),groups=new Set();
const tally={absent:0,ambiguous:0,outside:0,matched:0,tag:0,memo:0};
for(const x of reports){
 const record=index.get(x.state+":"+x.ccn),rows=ui.periodSurveyRows(record,x);
 original.set(x.report_key,{x,amounts:Array(16).fill(null),details:[]});
 if(!record){assert.equal(rows.length,0);tally.absent++;continue}
 if(rows===null){assert.notDeepEqual(record.directory_sources,["hospital"]);tally.ambiguous++;continue}
 assert.deepEqual(record.directory_sources,["hospital"]);
 const dates=record.rows.filter(a=>Date.parse(a[2])>=Date.parse(x.period_begin)&&Date.parse(a[2])<=Date.parse(x.period_end));
 assert.deepEqual(dates,rows);
 if(!rows.length){tally.outside++;continue}
 tally.matched++;
 for(const row of rows){
  assert(row[1]);assert(!observations.has(row[0]));observations.add(row[0]);
  groups.add(JSON.stringify([x.report_key,row[1],row[2]]));tally[row[7]]++;
 }
}
assert.deepEqual(tally,{absent:140,ambiguous:3,outside:1831,matched:1587,tag:5755,memo:3665});
assert.equal(observations.size,9420);assert.equal(groups.size,3513);
assert.equal(original.size,3561);assert.equal(new Set(ui.fiscalMeasures.map(x=>x[0])).size,38);
{
 const pin=ui.hospitalDetailPin;
 const columns=pin.checks.map(([none,neg,zero,pos])=>[...Array(none).fill(null),...Array(neg).fill(-3),...Array(zero).fill(0),...Array(pos).fill(42)]);
 const doc={...pin.header,records:reports.map((x,i)=>[pin.header.keys.map(k=>x[k]),columns.map(a=>a[i])])};
 const values=ui.validatedFiscalDetail(doc,pin,original);
 for(const [id,row] of values)original.get(id).details=[...row.slice(15),...row.slice(0,15)];
 for(const corrupt of [r=>r[0][0][4]="2026-01-01",r=>r[0][0]=r[1][0],r=>r[0][1].pop(),r=>r[0][1][0]=0.01,r=>r[0][1][0]=9007199254740992,r=>r[0][1][0]="0"]){
  const records=structuredClone(doc.records);corrupt(records);
  assert.throws(()=>ui.validatedFiscalDetail({...doc,records},pin,original))
 }
}
const items=reports.map(x=>({provider:{ccn:x.ccn,state:x.state,source:"hospital",name:"Test"},report:x}));
const [header,...rows]=ui.hospitalFinancialCSV(items,original,Array.from({length:22},(_,i)=>16+i));
assert.equal(rows.length,78342);
assert.equal(rows.filter(r=>r[8]!==null).length,61138);
for(const [i,row] of rows.entries()){
 const x=reports[Math.floor(i/22)],j=i%22;
 assert.equal(row.length,header.length);
 assert.equal(row[3],x.report_key);assert.equal(row[4],x.period_begin);assert.equal(row[5],x.period_end);
 assert.equal(row[14],ui.hospitalDetailPin.sha);
 assert.equal(row[13],j<7?ui.hospitalFiscalPin.header.puf:ui.hospitalFiscalPin.header.archive)
}
original.get(reports[0].report_key).details=null;
assert.throws(()=>ui.hospitalFinancialCSV([items[0]],original,[16]));
console.log("Fiscal-period join",tally,"Reported keys",groups.size,"Synthetic detail export",rows.length);

// Independently matched to the original October health and fire CSVs by CCN, state,
// report, survey date, deficiency tag and severity, including repeated observations.
vm.runInContext(cut("const nursingCitationFamilies=","\n")+cut("function nursingPeriodRows(","function nursingPeriodPanel(")+"\nthis.match=nursingPeriodRows",context);
const nursing=read("hcris-capacity/snf.json","fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f");
const base=read("cms-nursing-regulatory/manifest.json","509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948");
const periods=new Map(),seen=new Set(),providers=new Set();
let matched=0,health=0,fire=0,allRows=0;
for (const x of nursing.records){
 const key=x.state+":"+x.ccn;
 if(!periods.has(key))periods.set(key,[]);
 periods.get(key).push(x)
}
assert.equal(periods.size,12894);
assert.deepEqual(base.sources.health_citations.fields,base.sources.fire_citations.fields);
for(const [bucket,pin] of Object.entries(base.shards)){
 const shard=read("cms-nursing-regulatory/shards/"+bucket+".json",pin.sha256);
 assert.equal(shard.bucket,bucket);
 for(const [ccn,r] of Object.entries(shard.records)){
  const key=bucket.slice(0,2)+":"+ccn;
  allRows+=r.health_citations.length+r.fire_citations.length;
  for(const x of periods.get(key)||[]){
   const rows=context.match(r,x);
   if(rows.length){matched++;providers.add(key)}
   for(const {family,position,row} of rows){
    const id=key+":"+family+":"+position;
    assert(!seen.has(id));seen.add(id);
    assert.equal(row,r[family][position-1]);
    assert(Date.parse(row[0])>=Date.parse(x.period_begin)&&Date.parse(row[0])<=Date.parse(x.period_end));
    if(family==="health_citations")health++;else fire++
   }
  }
 }
}
assert.deepEqual([allRows,matched,providers.size,seen.size,health,fire],[619069,11222,11021,154959,108479,46480]);
console.log("Nursing cost reports",matched,"Health rows",health,"Fire and emergency rows",fire);
