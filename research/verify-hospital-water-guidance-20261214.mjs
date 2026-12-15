import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
const code=fs.readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const bound=code.slice(code.indexOf("const hospitalWaterAppendix="),code.indexOf("/* A source-native reading view, not a reconstructed survey report. */"));
const ctx=vm.createContext({
 node:(tag,cls,msg)=>({tag,cls,msg}), panel:(title,...children)=>({title,children}), add:(...children)=>({children}),controls:()=>({}),URL
});
const fiscal=code.split("\n").find(line=>line.startsWith("function fiscalDate(v)"));
assert.ok(fiscal);
const helpers=code.split("\n").filter(line=>/^function (need|link|provenance)\(/.test(line));
assert.equal(helpers.length,3);
vm.runInContext(helpers.join("\n")+"\n"+fiscal+"\n"+bound,ctx);
assert.throws(()=>ctx.link("external","https://www.cms.gov/"),/Research navigation must remain in FacilitySignal/);
const row=[174322,"B67311","2026-05-14","Complaint","A0750","Infection Control Surveillance, Prevention","Standard","tag","Short Term"];
const canonical=ctx.hospitalWaterGuidance(row,["hospital"]);
assert.throws(()=>ctx.hospitalWaterPublisherReference("unexpected","https://example.com/"),/Unknown hospital water publisher reference/);
const references=canonical.children.flatMap(x=>x.children||[]).filter(x=>x.tag==="span");
assert.equal(references.length,2);
assert.equal(JSON.stringify(canonical).includes('"tag":"a"'),false);
assert.equal(canonical.id,"hospital-water-guidance");
assert.match(JSON.stringify(canonical),/does not establish a water-system deficiency, a Legionella finding or an outbreak/);
assert.match(JSON.stringify(canonical),/som107ap_a_hospitals.pdf#page=402/);
assert.match(JSON.stringify(canonical),/memo expired on September 2, 2025/);
for(const [date,phrase] of [["2025-09-05","is on or after"],["2025-09-04","predates"],["","no qualified survey date"],["2026-02-30","no qualified survey date"]]){
 const r=[...row];r[2]=date;assert.match(JSON.stringify(ctx.hospitalWaterGuidance(r,["hospital"])),new RegExp(phrase));
}
for(const [index,value] of [[4,"A0749"],[4,"A0750 "],[6,"Condition"],[7,"memo"],[8,"Rehab"],[8,"Long Term"],[8,"Psychiatric"]]){
 const r=[...row];r[index]=value;assert.equal(ctx.hospitalWaterGuidance(r,["hospital"]),null);
}
for(const d of [[],["rehabilitation"],["hospital","rehabilitation"],["hospital","hospital"]])assert.equal(ctx.hospitalWaterGuidance(row,d),null);
const detailStart=code.indexOf("async function hospitalFindingDetail(");
const detailEnd=code.indexOf("function emtalaExactQuery(",detailStart);
assert.ok(detailStart>=0 && detailEnd>detailStart);
const detail=code.slice(detailStart,detailEnd);
const hospitalMount=[...detail.matchAll(/const\s+waterGuidance\s*=\s*hospitalWaterGuidance\(row,candidates\);\s*if\(waterGuidance\)\s*app\.append\(waterGuidance\s*(?:,|\))/g)];
assert.equal(hospitalMount.length,1,"The exact hospital finding must mount CMS water guidance once, with or without an adjacent history panel.");
console.log("HOSPITAL_WATER_GUIDANCE_PASS 16 cases plus source wiring and wording");

if(process.argv[2]){
 const {createHash}=await import("node:crypto"),{join}=await import("node:path");
 const digest=v=>createHash('sha256').update(v).digest('hex');
 const root=join(process.argv[2],"web/cms-qcor-hospital");
 const data=fs.readFileSync(join(root,"manifest.json"));
 assert.equal(digest(data),"abf49ff108e06e7444fe8184d7137586866ee6e8f75e9a91a8f418a8cdfb149d");
 const keys=new Set(), providers=new Set(),regions=new Set(),ordinals=new Set();
 let historical=0, recent=0, refused=0, observed=0;
 for(const [id,pin] of Object.entries(JSON.parse(data).shards)){
  const body=fs.readFileSync(join(root,"shards",id+".json"));
  assert.equal(body.length,pin.bytes);
  assert.equal(digest(body),pin.sha256);
  for(const [ccn,r] of Object.entries(JSON.parse(body).records)){
   for(const row of r.rows){
    observed++;
    const actual=ctx.hospitalWaterGuidance(row,r.directory_sources);
    if(row[4]!=="A0750"){assert.equal(actual,null);continue}
    ordinals.add(row[0]);
    const included=row[6]==="Standard"&&row[7]==="tag"&&row[8]==="Short Term"&&r.directory_sources.join(",")==="hospital";
    if(!included){assert.equal(actual,null);refused++;continue}
    const earlier=row[2]<"2025-09-05";
    assert.equal(actual.id,"hospital-water-guidance");
    assert.ok(JSON.stringify(actual).includes(earlier?"predates":"is on or after"));
    if(earlier)historical++;else recent++;
    const state=id.slice(0,2);regions.add(state);providers.add(state+ccn);keys.add(JSON.stringify([state,ccn,row[1],row[2]]));
   }
  }
 }
 assert.deepEqual([observed,ordinals.size,providers.size,keys.size,regions.size,historical,recent,refused],
                  [284391,640,331,415,47,360,55,225]);
 console.log("Verified exact hospital guidance scope across",observed,"original rows");
}
