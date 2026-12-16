import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
const [candidate, pack]=process.argv.slice(2);
const js=fs.readFileSync(candidate,"utf8");
const bridge={URL,URLSearchParams,need:(v,m)=>{if(!v)throw Error(m)},waterFamilies:{},buildingScopes:{},waterBoundary:"Same reported building/lot; not current compliance"};
vm.createContext(bridge);
const route=js.split("\n").find(x=>x.startsWith("function route("));
const pin=js.split("\n").find(x=>x.startsWith("const waterPin="));
const sections=js.slice(js.indexOf("const waterExactFamilies="),js.indexOf("function waterExactPublisher("));
vm.runInContext([route,pin,'function waterRoute(p={}){return route("commercial",{context:"building-water",...p})}',sections].join("\n")+";globalThis.families=waterExactFamilies;globalThis.digest=waterPin.sha;",bridge);
const d=JSON.parse(fs.readFileSync(pack,"utf8"));
const columns=d.columns, base="https://jeremyhennessy.github.io/FacilitySignal/product/";
const context={page:"2",back:"boro=MANHATTAN&family=FS-094",other:"127"};
let scopes=0,links=0,withheld=0;
for(const s of d.sites){
 const info=Object.fromEntries(d.columns["FS-182"].map((k,i)=>[k,s[i]]));
 const key=info.bin_bbl;if(!key)continue;
 const records={...d.properties[key]};
 if(records["FS-188"])records["FS-189"]=d.parcels[key.split("/")[1]];
 const site={row:info.row,bin_bbl:key,records};
 for(const family of bridge.families){
 const rows=records[family];if(!rows?.length)continue;
 bridge.waterFamilies[family]=family;
 const output=bridge.waterRecordLinkExport(d,site,{...context,family},family,base);
 const ids=rows.map(r=>r[columns[family].indexOf("row")]);
 const eligible=ids.filter(id=>typeof id==="string"&&/^[A-Za-z0-9_.~-]{1,100}$/.test(id)&&ids.filter(x=>x===id).length===1);
 assert.equal(output.values.length,eligible.length);
 assert.equal(output.unlinked,rows.length-eligible.length);
 output.values.forEach((v,i)=>{
  const [s,lot,label,id,dataset,clock,hash,href,scope]=v;
  assert.equal(id,eligible[i]);assert.equal(s,site.row);assert.equal(lot,key);
  assert.equal(dataset,d.sources[family].dataset);assert.equal(clock,d.sources[family].rows_updated_utc);assert.equal(hash,bridge.digest);
  assert.ok(scope);assert.equal(label,family);
  const u=new URL(href);assert.equal(u.href.split("#")[0],base);
  const q=Object.fromEntries(new URLSearchParams(u.hash.split("?")[1]));
  assert.deepEqual(q,{context:"building-water",site:site.row,family,record:id,pack:hash,from_family:family,...context});
  assert.equal(bridge.waterExactSelection(d,site,q),rows[ids.indexOf(id)]);
  assert.throws(()=>bridge.waterExactSelection(d,site,{...q,pack:"wrong"}));
 });
 scopes++;links+=eligible.length;withheld+=rows.length-eligible.length;
}
}
const synthetic={columns:{"FS-094":["row"],"FS-184":["row"]},sources:{"FS-094":{dataset:"synthetic",rows_updated_utc:"synthetic"},"FS-184":{} }};
const site={row:"test",bin_bbl:"a/b",records:{"FS-094":[["unique"],["dup"],["dup"],[null],[""],["a/b"],["https://example.org"],["x".repeat(101)]],"FS-184":[["source"]] }};
assert.equal(bridge.waterRecordLinkExport(synthetic,site,{},"FS-094",base).values.length,1);
assert.equal(bridge.waterRecordLinkExport(synthetic,site,{},"FS-094",base).unlinked,7);
assert.equal(bridge.waterRecordLinkExport(synthetic,site,{},"FS-184",base).values.length,0);
console.log(JSON.stringify({scopes,links,withheld,refusals:8}));
