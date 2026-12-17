import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
const s=fs.readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const slice=(a,b)=>{const i=s.indexOf(a),j=s.indexOf(b,i+1);assert(i>=0&&j>i);return s.slice(i,j)};
let recovery;
const context={location:{hash:"#certification-registry?registry=clia&key=02D0000001",reload(){this.reloaded=(this.reloaded??0)+1}},serial:1, nodes:[],
 node:(...args)=>args, button:(name,fn)=>{recovery=fn;return name}, panel:()=>({dataset:{},replaceChildren(...x){this.contents=x},append(x){this.contents.push(x);}}),
 app:{append(x){context.nodes.push(x)}}, need(x){if(!x)throw Error("invalid")},
 certificationManifest:async ()=>{throw context.failure}, certificationSources:{clia:1}, certificationKey:()=>true};
vm.createContext(context);
vm.runInContext(slice("const certificationBucket=","async function certificationManifest")+slice("function certificationRetryAllowed","/* Source-scoped, separately admitted CMS hospice"),context);
const allow=context.certificationRetryAllowed;
const path="cms-certification/shards/"+vm.runInContext('certificationBucket("clia","02D0000001")',context)+".json";
assert.equal(allow({status:503,sourcePath:path},"clia","02D0000001"),true);
assert.equal(allow({status:503,sourcePath:"cms-certification/manifest.json"},"clia",""),true);
for(const e of [{status:403,sourcePath:path},{status:429,sourcePath:path},{status:503,sourcePath:"cms-certification/shards/clia-999.json"},{status:503,sourcePath:path+"?key=other"},{status:200,sourcePath:path},new Error("Source edition changed")]){
 assert.equal(allow(e,"clia","02D0000001"),false);
}
context.failure={status:503,sourcePath:"cms-certification/manifest.json"};
const live={aborted:false}; await context.certificationResearch({registry:"clia",key:"02D0000001"},live,1);
assert.equal(context.nodes[0].dataset.ready,"error");assert.equal(context.location.reloaded,undefined);
recovery();assert.equal(context.location.reloaded,1);
context.location.hash="#other";recovery();assert.equal(context.location.reloaded,1);
context.location.hash="#certification-registry?registry=clia&key=02D0000001";live.aborted=true;
recovery();assert.equal(context.location.reloaded,1);
console.log("Scoped explicit registry retry: route, trust and failure controls passed.");
