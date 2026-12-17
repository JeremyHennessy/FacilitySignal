import assert from "node:assert/strict";
import fs from "node:fs";
import crypto from "node:crypto";
import vm from "node:vm";
const js=fs.readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const a=js.indexOf("const hospiceObservationKeys="),b=js.indexOf("function renderHospiceSurveyRows",a);
const edition="a553bf377fa9a6fb4ec27c11c822bfe4f65c22ca9a5cec84c2010623c9817ef6";
const c=vm.createContext({hospiceSurveySource:edition});vm.runInContext(js.slice(a,b),c);
const ref=p=>c.hospiceObservationRef(new URLSearchParams(p));
const P=(state,row)=>({state,row:String(row),edition});
assert.equal(ref({state:"AL",q:"2"}),undefined);
for(const row of ["","02","0","1","89043","999999","2.0","-2","2e1"])assert.equal(ref(P("AL",row)),null);
assert.equal(ref(P("all",2)),null);
assert.equal(ref({...P("AL",2),edition:"wrong"}),null);
assert.equal(ref({...P("AL",2),event:"ABCDEFG"}),null);
assert.equal(ref(new URLSearchParams(P("AL",2)).toString()+"&row=2"),null);
assert(c.hospiceObservationMatches([2,"AL"],ref(P("AL",2))));
assert(!c.hospiceObservationMatches([2,"AK"],ref(P("AL",2))));
assert(!c.hospiceObservationMatches([3,"AL"],ref(P("AL",2))));
if(process.argv[2]){
 const root=process.argv[2]+"/web/cms-qcor-hospice/",m=JSON.parse(fs.readFileSync(root+"manifest.json")),ids=new Map();
 const al=[];
 assert.equal(m.source.source_sha256,edition);
 for(const [state,pin] of Object.entries(m.shards)){
  const bytes=fs.readFileSync(root+"shards/"+state+".json");
  assert.equal(crypto.createHash("sha256").update(bytes).digest("hex"),pin.sha256);
  const {rows}=JSON.parse(bytes);assert.equal(rows.length,pin.rows);
  for(const x of rows){
   const q=ref(P(state,x[0]));assert(q&&c.hospiceObservationMatches(x,q)&&!ids.has(x[0]));
   assert(!c.hospiceObservationMatches(x,ref(P(state==="AL"?"AK":"AL",x[0]))));
   ids.set(x[0],state);if(state==="AL"&&al.length<3)al.push([x[0],x[4],x[17],x[23]]);
  }
 }
 assert.equal(ids.size,78509);assert.equal(89042-1-ids.size,10532);
 console.log(JSON.stringify({sourceRows:ids.size,heldOrExcluded:10532,shards:Object.keys(m.shards).length,firstAlabama:al}));
}
