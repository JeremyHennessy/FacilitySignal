import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import vm from "node:vm";
import assert from "node:assert/strict";
const root=process.argv[2]||".";
const product=fs.readFileSync(path.join(root,"product/product.js"),"utf8");
const block=(start,end)=>{const i=product.indexOf(start),j=product.indexOf(end,i);assert(i>=0&&j>i);return product.slice(i,j)};
const ui={need:assert,URL,URLSearchParams,location:{href:"https://jeremyhennessy.github.io/FacilitySignal/product/"},key:r=>r.state+":"+r.ccn};
vm.createContext(ui);
vm.runInContext(block("function route(","function parse(")+block("const nursingStatementPin=","async function addNursingStatement(")+
 "Object.assign(this,{nursingStatementPin,nursingCostIDs})",ui);
const pin=ui.nursingStatementPin;
function load(file,sha){
 const raw=fs.readFileSync(path.join(root,"web",file));
 assert.equal(crypto.createHash("sha256").update(raw).digest("hex"),sha);
 return JSON.parse(raw)
}
const capacity=load("hcris-capacity/snf.json",pin.header.cohort).records;
const groups=new Map(),items=[];
for(const report of capacity){
 const provider={source:"nursing",name:"Sample",ccn:report.ccn,state:report.state},k=ui.key(provider);
 if(!groups.has(k))groups.set(k,[]);
 groups.get(k).push(report);items.push({provider,report})
}
const fake=()=>{
 const vectors=pin.states.map(([plus,zero,negative,absent,split],i)=>[...Array(plus).fill(i===7?4:2),...Array(zero).fill(0),...Array(negative).fill(-5),...Array(absent).fill(null),...Array(split).fill("split")]);
 return {...pin.header,records:capacity.map((r,j)=>{
  let mask=0;
  const a=vectors.map((list,i)=>{if(list[j]==="split"){mask|=1<<i;return null}return list[j]});
  return [pin.header.keys.map(k=>r[k]),a,mask]
 })}
};
const pack=process.argv[2]?load("cms-snf-expenses/statement.json",pin.sha):fake();
const data=ui.nursingStatementMap(pack,groups);
assert.equal(data.size,13408);
const rows=ui.nursingCostCSV(items,data);
assert.equal(rows.length,13409);
for(let k=1;k<rows.length;k++){
 const row=rows[k],x=items[k-1].report;
 assert.equal(row.length,rows[0].length);
 assert.equal(row[0],x.report_key);assert.equal(row[1],x.ccn);assert.equal(row[2],x.state);
 assert.equal(row[8],pin.sha);assert.equal(new URLSearchParams(new URL(row[10]).hash.split("?")[1]).get("report"),x.report_key);
 for(let i=0;i<10;i++){
  const v=data.get(row[0]);
  assert.equal(row[11+i*3],v.values[i]);
  if(v.mask&(1<<i))assert.equal(row[12+i*3],"split")
 }
}
const opts={source:"nursing"};
for(let i=0;i<10;i++){
 const [pos,zero,neg,missing,held]=pin.states[i];
 for(const [cost_state,n] of Object.entries({reported:pos+zero+neg,negative:neg,missing,split:held})){
  assert.equal(ui.nursingStatementMatches(items,data,{...opts,cost_state},i).length,n)
 }
}
const low=ui.nursingStatementMatches(items,data,{...opts,order:"lowest"},0);
assert(low[0]&&data.get(low[0].report.report_key).values[0]<0);
assert.throws(()=>ui.nursingStatementMatches(items,data,{...opts,cost_state:"split",at_least:"1"},2));
assert.equal(ui.nursingSharedPeriod([items[0],items[0]]),null);
assert.throws(()=>ui.nursingCostRow(data,{...items[0],provider:{...items[0].provider,state:"ZZ"}}));
pack.records[0][0][1]="wrong";
assert.throws(()=>ui.nursingStatementMap(pack,groups));
console.log("All 13,408 report identities, amount states, ten-field exports and filters passed");
