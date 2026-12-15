import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
const src=fs.readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const fn=src.slice(src.indexOf("const nursingWaterAppendix="),src.indexOf("async function nursingFindingDetail"));
const fiscal=src.split("\n").find(l=>l.startsWith("function fiscalDate(v)"));
const context={panel:(title,...parts)=>({title,parts}),node:(tag,cls,msg)=>({tag,cls,msg}),add:(...parts)=>({parts}),provenance:(label,url)=>({label,url,kind:"provenance"})};
vm.createContext(context);vm.runInContext(fiscal+"\n"+fn,context);
const h="health_citations";
const row=(date,tag)=>[date,"Complaint",tag];
const valid=context.nursingWaterGuidance(h,row("2025-04-25","F0880"));
assert.equal(valid.id,"nursing-finding-water-guidance");
assert.match(JSON.stringify(valid),/on or after/);
assert.match(JSON.stringify(valid),/does not establish a water-system deficiency, a Legionella finding or an outbreak/);
assert.equal(valid.parts[2].parts[2].url,"https://www.cms.gov/Regulations-and-Guidance/Guidance/Manuals/Downloads/som107ap_pp_guidelines_ltcf.pdf#page=822");
assert.match(JSON.stringify(context.nursingWaterGuidance(h,row("2025-04-24","F0880"))),/predates/);
for(const date of ["","2025-02-29","2025-04-25T05:00:00Z"])assert.match(JSON.stringify(context.nursingWaterGuidance(h,row(date,"F0880"))),/No qualified survey date/);
for(const tag of ["F880","F0881","X0880","F08800",""," F0880"])assert.equal(context.nursingWaterGuidance(h,row("2025-04-25",tag)),null);
assert.equal(context.nursingWaterGuidance("fire_citations",row("2025-04-25","F0880")),null);
assert.equal(context.nursingWaterGuidance(h,null),null);
console.log("Nursing F880 exact tag, date boundary, source and no-attribution controls passed");

if(process.argv[2]){
 const {createHash}=await import("node:crypto"),{join}=await import("node:path");
 const dig=b=>createHash("sha256").update(b).digest("hex");
 const root=join(process.argv[2],"web/cms-nursing-regulatory");
 const raw=fs.readFileSync(join(root,"manifest.json"));
 assert.equal(dig(raw),"509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948");
 const manifest=JSON.parse(raw), providers=new Set();
 let exact=0,older=0,current=0,undated=0,rows=0;
 for(const [id,pin] of Object.entries(manifest.shards)){
  const b=fs.readFileSync(join(root,"shards",id+".json"));
  assert.equal(b.length,pin.bytes);assert.equal(dig(b),pin.sha256);
  const shard=JSON.parse(b);assert.equal(shard.release,manifest.release);assert.equal(shard.bucket,id);
  for(const [ccn,record] of Object.entries(shard.records)) for(const family of [h,"fire_citations"]){
   for(const recordRow of record[family]){
    rows++;
    const view=context.nursingWaterGuidance(family,recordRow);
    if(family!==h||recordRow[2]!=="F0880"){assert.equal(view,null);continue}
    assert.equal(view.id,"nursing-finding-water-guidance");exact++;providers.add(id.slice(0,2)+":"+ccn);
    const caption=JSON.stringify(view);
    if(caption.includes("No qualified survey date"))undated++;
    else if(recordRow[0]<"2025-04-25"){assert.match(caption,/predates/);older++}
    else {assert.match(caption,/on or after/);current++}
   }
  }
 }
 assert.deepEqual([Object.keys(manifest.shards).length,exact,providers.size,older,current,undated],[415,24413,12011,15548,8865,0]);
 console.log(JSON.stringify({rows,exact,providers:providers.size,older,current,undated}));
}
