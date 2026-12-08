// Run: node research/check_nursing_date_context_default_20261208.mjs
// Read-only acceptance for six exact published shards and the native helper.
import fs from "node:fs";
import {createHash} from "node:crypto";
const read=path=>fs.readFileSync(new URL("../"+path,import.meta.url),"utf8");
const sha=bytes=>createHash("sha256").update(bytes).digest("hex");
const src=read("product/product.js"),manifest=JSON.parse(read("web/cms-nursing-regulatory/manifest.json"));
const line=prefix=>{const out=src.split("\n").filter(l=>l.startsWith(prefix));if(out.length!==1)throw Error(prefix);return out[0]};
const snippet=src.slice(src.indexOf("const nursingDateAxes=["),src.indexOf("function nursingDateContextPanel("));
const api=Function(["const need=(x,m)=>{if(!x)throw Error(m)};",line("function fiscalDate("),line("const exactObjectKeys="),line("const nursingRegulatorySources="),line("const nursingRegulatoryOrder="),snippet,"return {nursingDateAxes,nursingCorrectionDateAxes,nursingDenialDateAxes,nursingDateContext,nursingDateReferences,nursingDateContextDefaultAxis,nursingDateAxisKey};"].join("\n"))();
const assert=(x,m)=>{if(!x)throw Error(m)};
let providerCount=0,choices=0,overrides=0,oldEmpty=0,penaltyFixture=false,fireFixture=false;
for(const bucket of ["AK-0","AL-0","HI-4","PR-0","NY-0","VT-0"]){
 const bytes=read("web/cms-nursing-regulatory/shards/"+bucket+".json"),data=JSON.parse(bytes);
 assert(sha(bytes)===manifest.shards[bucket].sha256&&manifest.shards[bucket].providers===Object.keys(data.records).length,bucket+" exact pin");
 for(const [id,record] of Object.entries(data.records)){
  providerCount++;
  for(const axes of [api.nursingDateAxes,api.nursingCorrectionDateAxes,api.nursingDenialDateAxes]){
   const c=api.nursingDateContext(record,axes),first=api.nursingDateAxisKey(axes[0]),latest=c.order[0];
   if(latest&&!api.nursingDateReferences(c,first,latest).length)oldEmpty++;
   const known=[...c.order,...([...c.undated.values()].some(x=>x.length)?["undated"]:[])];
   for(const date of known){
    const axis=api.nursingDateContextDefaultAxis(c,date,""),observations=api.nursingDateReferences(c,axis,date);
    const firstPopulated=axes.find(a=>api.nursingDateReferences(c,api.nursingDateAxisKey(a),date).length>0);
    assert(observations.length>0&&axis===api.nursingDateAxisKey(firstPopulated),bucket+" natural default must expose actual evidence");
    choices++;
    assert(api.nursingDateContextDefaultAxis(c,date,first)===first&&api.nursingDateContextDefaultAxis(c,date,"bad-axis")==="bad-axis","explicit axis replaced");
    overrides+=2;
    if(bucket==="PR-0"&&id==="405034"&&axes===api.nursingDateAxes&&date===latest){
     assert(date==="2026-05-19"&&axis==="penalties:penalty_date"&&observations.length===1&&!api.nursingDateReferences(c,first,date).length,"newest penalty fixture");
     penaltyFixture=true;
    }
    if(bucket==="NY-0"&&id==="335148"&&axes===api.nursingCorrectionDateAxes&&date===latest){
     assert(date==="2026-04-24"&&axis==="fire_citations:reported_correction_date"&&observations.length===8&&!api.nursingDateReferences(c,first,date).length,"newest fire fixture");
     fireFixture=true;
    }
   }
   assert(api.nursingDateContextDefaultAxis(c,"1900-01-01","")===first,"invalid date must not repair the requested date");
  }
 }
}
assert(providerCount===120&&choices===1587&&overrides===3174&&oldEmpty===24&&penaltyFixture&&fireFixture,"verified sample envelope changed");
console.log(JSON.stringify({providerCount,choices,overrides,oldEmpty,penaltyFixture,fireFixture}));
