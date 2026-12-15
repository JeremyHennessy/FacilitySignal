import assert from "node:assert/strict";
import vm from "node:vm";
import fs from "node:fs";
const source=fs.readFileSync(new URL("../product/product.js", import.meta.url),"utf8");
const s=source.slice(source.indexOf("const waterExactFamilies"),source.indexOf("function waterExactDetail"));
assert.ok(s.includes("waterExactSelection"));
const ctx=vm.createContext({waterPin:{sha:"a".repeat(64)},need:(ok,why)=>{if(!ok)throw Error(why)}});
vm.runInContext(s,ctx);
const cols={ "FS-094":["value","row"],"FS-095":["row","code"] };
const d={columns:cols},a=["001","row~A"],b=["row~A","CODE"];
const site={records:{"FS-094":[a],"FS-095":[b]}};
const p={pack:ctx.waterPin.sha,family:"FS-094",record:"row~A"};
assert.equal(ctx.waterExactSelection(d,site,p),a);
assert.equal(ctx.waterExactSelection(d,site,{...p,family:"FS-095"}),b);
for(const x of [{pack:"b".repeat(64)},{pack:""},{family:"FS-183"},{family:"__proto__"},{record:""},{record:"other"},{record:"a".repeat(101)},{record:"row/A"}])
 assert.throws(()=>ctx.waterExactSelection(d,site,{...p,...x}),/verified|matching/);
assert.throws(()=>ctx.waterExactSelection(d,{records:{"FS-094":[a,a]}},p),/one exact matching/);
assert.throws(()=>ctx.waterExactSelection(d,{records:{"FS-094":[["002","row-B"]]}},p),/one exact matching/);
assert.throws(()=>ctx.waterExactSelection({columns:{"FS-094":["value"]}},site,p),/one exact matching/);
assert.match(source,/Object\.hasOwn\(p,"record"\)===Object\.hasOwn\(p,"pack"\)/);
console.log("Exact city registration and inspection identity, edition controls, and 11 refusal cases passed");

assert.equal(ctx.waterExactPublisher("FS-094","y4fw-iqfr"),"https://data.cityofnewyork.us/City-Government/NYC-Cooling-Tower-Registrations/y4fw-iqfr");
assert.equal(ctx.waterExactPublisher("FS-095","f9wb-g8mb"),"https://data.cityofnewyork.us/Health/NYC-Cooling-Tower-System-Inspection-Results/f9wb-g8mb/data");
for(const [family,dataset] of [["FS-094","f9wb-g8mb"],["FS-095","y4fw-iqfr"],["FS-094","y4fw-iqfr?evil"],["FS-095","FS-095"],["FS-095","https://example.org"],["FS-182","y4fw-iqfr"],["__proto__","y4fw-iqfr"]])assert.equal(ctx.waterExactPublisher(family,dataset),null);
console.log("Two canonical publisher URLs and seven mismatch refusals passed");
