import fs from "node:fs";
import crypto from "node:crypto";
import assert from "node:assert/strict";
import vm from "node:vm";
import path from "node:path";

const [productFile,webRoot]=process.argv.slice(2);
const script=fs.readFileSync(productFile,"utf8");
const slice=(start,end)=>{const a=script.indexOf(start),b=script.indexOf(end,a+start.length);assert.ok(a>=0&&b>a);return script.slice(a,b)};
const route=script.split("\n").find(x=>x.startsWith("function route("));
const csv=script.split("\n").find(s=>s.startsWith("function csv("));
const location=new URL("https://jeremyhennessy.github.io/FacilitySignal/product/#historical-reports");
let downloaded;
const doc={createElement:()=>({click(){},remove(){}}),body:{append(){}}};
const URLControl=class extends URL { static createObjectURL(blob){downloaded=blob;return "blob:fixture"} static revokeObjectURL(){} };
const context={URL:URLControl,URLSearchParams,location,document:doc,setTimeout:()=>{},Blob,n:String,
  node:()=>doc.createElement(),lazyEvidence:(_,build)=>build(),namedTable:(_,name,headers,rows)=>({name,headers,rows}),
  link:(label,href)=>({label,href}),button:(_,act)=>act};
const impl=vm.runInNewContext(route+"\n"+csv+"\n"+slice("function fiscalDistribution(","function citationTrends(")+"\nfiscalDistribution",context);
function read(file,digest){
 const data=fs.readFileSync(path.join(webRoot,file));
 assert.equal(crypto.createHash("sha256").update(data).digest("hex"),digest);
 return JSON.parse(data);
}
const prop=read("cms-hospital-fy2024/property-periods.json","b4aa66f4d1d3022a2edef36ef2c971ca6b5f042f04166fd405e9b59f3faf11d4");
const stmt=read("cms-hospital-fiscal-detail/statement.json","6a4aacb73dfd4fb9e1e4c7036869fc4e56b7981206c2ab7bafc38a98993a1b36");
const byKey=new Map(stmt.records.map(r=>[r[0][0],r]));
assert.equal(byKey.size,3561);
const rows=prop.records.map(([k,values])=>{
 const other=byKey.get(k[0]);assert.deepEqual(k,other[0]);assert.equal(values.length,16);assert.equal(other[1].length,22);
 return {report:{period_begin:k[3],period_end:k[4]},state:k[2],values:[...values.map(v=>v===null?null:Number(v)),...other[1]]};
});
assert.equal(rows.length,3561); assert.equal(new Set(prop.records.map(r=>r[0][0])).size,3561);
const money=new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"});
const counters={measureScopes:0,cohorts:0,missing:0,zeros:0,losses:0,insufficient:0,negativeMedians:0,halfMedians:0};
const parse=line=>line.split('","').map(x=>x.replace(/^"|"$/g,"")); // fixture labels/routes contain no quotes
async function run(items,p,sourceLabel,index){
 const expected=new Map();
 for(const item of items){
  const {period_begin,period_end}=item.report, key=period_begin+"/"+period_end;
  if(!expected.has(key))expected.set(key,[0,[]]);
  const group=expected.get(key);group[0]++;
  const x=item.values[index];
  if(x===null)counters.missing++;
  else {assert.ok(Number.isSafeInteger(x));if(x===0)counters.zeros++;if(x<0)counters.losses++;group[1].push(BigInt(x));}
 }
 const [,,table]=impl(items,p,sourceLabel,r=>r.values[index]);
 impl(items,p,sourceLabel,r=>r.values[index])[1]();
 const data=(await downloaded.text()).trimEnd().split("\r\n").map(parse);
 assert.equal(data.length-1,expected.size);
 assert.equal(table.rows.length,expected.size);
 assert.equal(new Set(data.slice(1).map(r=>r[2])).size,expected.size);
 for(let i=1;i<data.length;i++){
  const [category,label,key,total,reported,excluded,median,href]=data[i];
  assert.equal(category,p.source); assert.equal(label,sourceLabel);
  const [count,values]=expected.get(key); values.sort((a,b)=>a<b?-1:a>b?1:0);
  const m=values.length,lo=(m-1)>>1,hi=m>>1,twice=m<2?null:values[lo]+values[hi];
  assert.deepEqual([+total,+reported,+excluded],[count,m,count-m]);
  if(twice===null){assert.equal(median,"");counters.insufficient++;}
  else {
   assert.equal(+median,Number(twice)/2);
   if(twice<0n)counters.negativeMedians++;
   if(twice%2n)counters.halfMedians++;
  }
  const dest=new URL(href),params=new URLSearchParams(dest.hash.split("?")[1]);
  const expectedParams={...p,period:key};delete expectedParams.page;
  assert.equal(dest.hash.split("?")[0],"#historical-reports");
  assert.deepEqual(Object.fromEntries(params),expectedParams);
  assert.equal(table.rows[i-1][0].href,"#"+href.split("#")[1]);
  assert.equal(table.rows[i-1][4],twice===null?"Insufficient values":money.format(Number(twice)/2));
  counters.cohorts++;
 }
 counters.measureScopes++;
}
for(let i=0;i<38;i++){
 const p={source:"hospital",finance:"fixture_"+i};
 await run(rows,{...p,page:"2"},"Measure "+i,i);
 await run(rows.filter(x=>x.state==="CA"),{...p,state:"CA",page:"3"},"Measure "+i,i);
 await run(rows.filter(x=>x.values[i]===null),{...p,amount_state:"missing"},"Measure "+i,i);
}
const snf=read("cms-snf-expenses/statement.json","f3d7547a84713553d25f863c07eb4e00ac8561d8e84a69b83c1762794ca4ffc7");
assert.equal(snf.records.length,13408);
assert.equal(new Set(snf.records.map(r=>r[0][0])).size,snf.records.length);
const snfRows=snf.records.map(([k,values,mask])=>{
 assert.equal(k.length,5);assert.equal(values.length,10);assert.ok(Number.isInteger(mask)&&mask>=0&&mask<32);
 return {report:{period_begin:k[3],period_end:k[4]},state:k[2],mask,values};
});
let splitAmounts=0;for(const r of snfRows)for(let i=0;i<10;i++)if(r.mask&(1<<i)){splitAmounts++;assert.equal(r.values[i],null);}
for(let i=0;i<10;i++){
 const p={source:"nursing",snf_cost:"fixture_"+i};
 await run(snfRows,{...p,page:"2"},"Nursing measure "+i,i);
 await run(snfRows.filter(x=>x.state==="CA"),{...p,state:"CA",page:"3"},"Nursing measure "+i,i);
 await run(snfRows.filter(x=>x.values[i]===null && !(x.mask&(1<<i))),{...p,cost_state:"missing"},"Nursing measure "+i,i);
 const held=snfRows.filter(x=>x.mask&(1<<i));
 if(held.length) await run(held,{...p,cost_state:"split"},"Nursing measure "+i,i);
}
const synthetic=[-2,-1,0,null].map((v,i)=>({report:{period_begin:"2024-01-01",period_end:i<2?"2024-06-30":"2024-12-31"},values:[v]}));
await run(synthetic,{source:"hospital",finance:"fixture_negative"},"Negative and zero",0);
assert.ok(counters.missing&&counters.zeros&&counters.losses&&counters.insufficient&&counters.negativeMedians&&counters.halfMedians);
console.log(JSON.stringify({hospitalReports:rows.length,hospitalMeasures:38,nursingReports:snfRows.length,nursingMeasures:10,splitAmounts,...counters}));
