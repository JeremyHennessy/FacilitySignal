import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
const code=fs.readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const bound=code.slice(code.indexOf("const hospitalWaterAppendix="),code.indexOf("/* A source-native reading view, not a reconstructed survey report. */"));
const ctx=vm.createContext({
 node:(tag,cls,msg)=>({tag,cls,msg}), panel:(title,...children)=>({title,children}), add:(...children)=>({children}),controls:()=>({}),need:(ok,message)=>assert.ok(ok,message),link:(title,url,cls)=>{assert.match(url,/^#/);return {title,url,cls};}
});
const fiscal=code.split("\n").find(line=>line.startsWith("function fiscalDate(v)"));
assert.ok(fiscal);
vm.runInContext(fiscal+"\n"+bound,ctx);
const row=[174322,"B67311","2026-05-14","Complaint","A0750","Infection Control Surveillance, Prevention","Standard","tag","Short Term"];
const canonical=ctx.hospitalWaterGuidance(row,["hospital"]);
assert.equal(canonical.id,"hospital-water-guidance");
assert.match(JSON.stringify(canonical),/does not establish a water-system deficiency, a Legionella finding or an outbreak/);
assert.match(JSON.stringify(canonical),/som107ap_a_hospitals.pdf#page=402/);
assert.match(JSON.stringify(canonical),/memo expired on September 2, 2025/);
const references=canonical.children.find(x=>x.children).children.filter(x=>x.tag==="a");
assert.equal(references.length,2);
for(const a of references){assert.equal(a.target,"_blank");assert.equal(a.rel,"noopener noreferrer");}
assert.throws(()=>ctx.hospitalWaterPublisherReference("unexpected","https://example.com/"),/Unknown hospital water publisher reference/);
for(const [date,phrase] of [["2025-09-05","is on or after"],["2025-09-04","predates"],["","no qualified survey date"],["2026-02-30","no qualified survey date"]]){
 const r=[...row];r[2]=date;assert.match(JSON.stringify(ctx.hospitalWaterGuidance(r,["hospital"])),new RegExp(phrase));
}
for(const [index,value] of [[4,"A0749"],[4,"A0750 "],[6,"Condition"],[7,"memo"],[8,"Rehab"],[8,"Long Term"],[8,"Psychiatric"]]){
 const r=[...row];r[index]=value;assert.equal(ctx.hospitalWaterGuidance(r,["hospital"]),null);
}
for(const d of [[],["rehabilitation"],["hospital","rehabilitation"],["hospital","hospital"]])assert.equal(ctx.hospitalWaterGuidance(row,d),null);
assert.equal(code.split("app.append(waterGuidance)").length,2);
console.log("HOSPITAL_WATER_GUIDANCE_PASS 16 cases plus source wiring and wording");
