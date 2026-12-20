import fs from "node:fs";
import { createHash } from "node:crypto";
import assert from "node:assert/strict";
const [beforeFile,afterFile,csvFile]=process.argv.slice(2);
const url="https://jeremyhennessy.github.io/FacilitySignal/product/";
const tagged=url+"?utm_source=chatgpt#historical-reports?source=nursing&snf_cost=plant";
const raw=fs.readFileSync(csvFile);
assert.equal(createHash("sha256").update(raw).digest("hex"),"53504bd6998df4abc9629733d7b65f977e3f3eaab59902179b42790eb5e04342","Expected the original admitted public export bytes");
const input=raw.toString(),re=/"((?:[^"]|"")*)"([,]|\r?\n|$)/gy;
const pack=[];let acc=[],last=0;
for(const m of input.matchAll(re)){
  assert.equal(m.index,last,"Malformed or noncanonical CSV fixture");
  last=m.index+m[0].length;acc.push(m[1].replaceAll('""','"'));if(m[2]!==","){pack.push(acc);acc=[]}
}
assert.equal(last,input.length);assert.equal(acc.length,0);
const [head,...observed]=pack;assert.equal(observed.length,13408);
const cols=Object.fromEntries(head.map((x,i)=>[x,i]));const keys=["report_key","ccn","state","period_begin","period_end"];
const ids=head.slice(11).filter((_,i)=>i%3===0);
const idSet=new Set(),items=[],data=new Map(),states=Object.create(null);
for(const row of observed){
  assert.equal(row.length,head.length);const identity=keys.map(k=>row[cols[k]]);
  const [rid,ccn,state]=identity;assert.match(ccn,/^[A-Z0-9]{6}$/);assert.match(state,/^[A-Z]{2}$/);assert(!idSet.has(rid));idSet.add(rid);
  let mask=0;
  const values=ids.map((key,k)=>{
    const v=row[cols[key]],q=row[cols[key+"_state"]];
    states[q]=(states[q]||0)+1;
    if(q==="split"){assert(k<5);assert.equal(v,"");mask|=1<<k}
    if((q==="split")||(q==="missing")){assert.equal(v,"");return null}
    assert.match(v,/^-?\d+$/);const n=Number(v);assert(Number.isSafeInteger(n));return n
  });
  data.set(rid,{identity,values,mask});
  items.push({provider:{source:"nursing",ccn,state,name:row[cols.provider]},report:Object.fromEntries(keys.map((k,i)=>[k,identity[i]]))})
}
function bind(file,here){
 const s=fs.readFileSync(file,"utf8");new Function(s);
 const between=(x,y)=>{const i=s.indexOf(x),j=s.indexOf(y,i+1);assert(i>=0&&j>i);return s.slice(i,j)};
 const constants=between("const nursingStatementPin=","function nursingStatementMap(");
 const route=between("function route(view","\n");
 const code=between("function nursingCostRow(","function nursingStatementMatches");
 const fn=new Function("location","URL","URLSearchParams","need","n",constants+"\n"+route+"\n"+code+"\nreturn {nursingCostCSV};");
 return fn(new URL(here),URL,URLSearchParams,(v,m)=>assert(v,m),String).nursingCostCSV
}
const before=bind(beforeFile,tagged)(items,data);
const after=bind(afterFile,tagged)(items,data);
const plain=bind(afterFile,url+"#historical-reports")(items,data);
const synthetic=bind(afterFile,url+"?utm_source=synthetic&test_marker=fixture#historical-reports")(items,data);
const asCsv=v=>{let text=String(v??"");if((typeof v!=="number")&&/^[\s]*[=+@-]/.test(text))text="'"+text;return text};
assert.deepEqual(before[0],head);assert.deepEqual(after[0],head);
let unchanged=0;
for(const [i,row] of observed.entries()){
 assert.deepEqual(before[i+1].map(asCsv),row);
 const expected=row.slice();const old=new URL(row[cols.report_url]);assert.equal(old.search,"?utm_source=chatgpt");old.search="";
 const f=Object.fromEntries(new URLSearchParams(old.hash.split("?")[1]));
 assert.deepEqual(f,{source:"nursing",state:row[cols.state],ccn:row[cols.ccn],report:row[cols.report_key]});
 expected[cols.report_url]=old.href;
 for(const exportRows of [after,plain,synthetic])assert.deepEqual(exportRows[i+1].map(asCsv),expected);
 unchanged+=head.length-1;
}
const generate=bind(afterFile,tagged);
const [good]=items;
for(const invalid of [{...good,provider:{...good.provider,state:good.provider.state==="WA"?"TX":"WA"}},{...good,provider:{...good.provider,source:"hospital"}},{...good,report:{...good.report,period_end:"2999-01-01"}}]){
 assert.throws(()=>generate([invalid],data),/No exact nursing statement/);
}
const casas=observed.find(v=>v[cols.ccn]==="035070"&&v[cols.report_key]==="1421179");
assert.equal(casas[cols.plant],"575050");assert.equal(casas[cols.plant_coordinate],"A000000/00500/00300");
console.log(JSON.stringify({reports:after.length-1,columns:head.length,stripCount:after.length-1,unchangedCells:unchanged,states,wrongIdentityRefused:3}));
