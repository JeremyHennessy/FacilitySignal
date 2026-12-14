// All seven certified directories. Neither geocoding nor ownership resolution.
import fs from "node:fs";
import crypto from "node:crypto";
import vm from "node:vm";
import assert from "node:assert/strict";
import path from "node:path";
const root=process.argv[2]||".";
const js=fs.readFileSync(path.join(root,"product/product.js"),"utf8");
function extract(start,end){
 const a=js.indexOf(start),b=js.indexOf(end,a);
 assert(a>=0&&b>a);return js.slice(a,b)
}
const ui={need:assert,key:r=>[r.source,r.state,r.ccn].join(":"),location:{href:"https://jeremyhennessy.github.io/FacilitySignal/product/"},URL,URLSearchParams};
vm.createContext(ui);
vm.runInContext(extract("const sourcePins=","const pins=")+extract("function route(","function parse(")+
 extract("const addressLimit=","async function addressResearch(")+"this.sources=sourcePins;",ui);
const records=[],oracle=new Map();
for(const [source,meta] of Object.entries(ui.sources)){
 const bytes=fs.readFileSync(path.join(root,"web/public-directory",source+".json"));
 assert.equal(crypto.createHash("sha256").update(bytes).digest("hex"),meta[3]);
 const data=JSON.parse(bytes);
 assert.equal(data.records.length,meta[2]);assert.equal(data.release,meta[1]);
 for(const r of data.records){
  const record={...r,source,release:data.release};
  records.push(record);
  const group=ui.addressKey(record);
  if(group){
   const fields=JSON.parse(group);
   assert.deepEqual(fields,[r.address,r.city,r.state,r.zip].map(v=>v.trim().split(/\s+/).join(" ").toUpperCase()));
   if(!oracle.has(group))oracle.set(group,new Set());
   oracle.get(group).add(ui.key(record))
  }
 }
}
const {shared,skipped}=ui.reportedAddressGroups(records);
assert.equal(records.length,48004);assert.equal(skipped,805);assert.equal(shared.length,501);
assert.equal(shared.filter(g=>new Set(g.map(r=>r.source)).size>1).length,394);
const both=ui.addressMatches(shared,{category:"hospital",other:"nursing"});
assert.equal(both.length,181);
assert.equal(ui.addressMatches(shared,{state:"AK",q:"021311"}).length,1);
assert.equal(ui.addressMatches(shared,{q:"no address should contain this"}).length,0);
const [header,...rows]=ui.addressExport(shared);
assert.equal(rows.length,1045);
assert.equal(new Set(rows.map(r=>r[2]+":"+r[7]+":"+r[3])).size,1045);
for(const list of shared){
 const expected=oracle.get(ui.addressKey(list[0]));
 assert.deepEqual(expected,new Set(list.map(ui.key)))
}
for(const r of rows){
 assert.equal(r.length,header.length);
 assert.equal(r[10],ui.sources[r[2]][3]);assert.equal(r[9],ui.sources[r[2]][1]);
 const hash=new URL(r[11]).hash.split("?")[1],p=new URLSearchParams(hash);
 assert.equal(p.get("ccn"),r[3]);assert.equal(p.get("state"),r[7]);assert.equal(p.get("source"),r[2]);
 const a=new URLSearchParams(new URL(r[12]).hash.split("?")[1]);
 assert.equal([a.get("source"),a.get("state"),a.get("ccn")].join(":"),r[0])
}
const first={address:"27 Test Street Ste 1",city:"City",state:"CA",zip:"90210"};
assert.equal(ui.addressKey(first),ui.addressKey({...first,address:"  27  TEST STREET   ste 1 "}));
for(const address of ["PO BOX 4","4 Post Office Box","No street","27 RR 1","",null])assert.equal(ui.addressKey({...first,address}),null);
for(const part of [{address:"27 Test Street Ste 2"},{address:"27 Test Street"},{city:"Other"},{state:"NY"},{zip:"90211"}])assert.notEqual(ui.addressKey(first),ui.addressKey({...first,...part}));
assert.throws(()=>ui.reportedAddressGroups([records[0],records[0]]));
console.log("Verified all 48,004 records, 501 address groups, 1,045 dossier links and 181 hospital/nursing matches.");
