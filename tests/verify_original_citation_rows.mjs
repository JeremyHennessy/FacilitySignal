// Exercise the product's actual literal column mapping, including leading zeros,
// blank footnotes, overlapping indicators and all original source row numbers.
import assert from "node:assert/strict";
import crypto from "node:crypto";
import fs from "node:fs";
import vm from "node:vm";
import path from "node:path";
const root=process.argv[2]||".", js=fs.readFileSync(path.join(root,"product/product.js"),"utf8");
const part=(a,b)=>{const i=js.indexOf(a),j=js.indexOf(b,i);assert(i>=0&&j>i);return js.slice(i,j)};
const ui={need:assert,URLSearchParams,URL,location:{href:"https://jeremyhennessy.github.io/FacilitySignal/product/"}};
vm.createContext(ui);
vm.runInContext(part("const sourcePins=","const pins=")+part("function route(","function parse(")+
 part("const nursingRegulatoryPin=","const nursingRegulatoryOrder=")+part("const nursingCitationFamilies=","const nursingCorrectionOptions=")+
 part("const originalNursingHash=","function originalCitationView(")+
 "Object.assign(this,{originalNursingHash,nursingCitationFamilies,nursingRegulatorySources,originalColumns,nursingRegulatoryPin})",ui);
const [health,fire]=ui.nursingCitationFamilies;
const provider={ccn:"000001",state:"AZ",name:"Example",address:"2 Main",city:"Town",zip:"00042"};
const row=["2026-07-20","Health","F0012","Category","Text","D","Past non-compliance","x",null,"blank"];
const a={row,position:1,family:health};
const sample=ui.originalNursingValues(provider,a,11*256+128+32+8+4+2);
assert.deepEqual([...sample.values],["000001","Example","2 Main","Town","AZ","00042","2026-07-20","29","Health","F","Category","0012","Text","D","Past non-compliance","","2","Y","Y","N","Y","N","2 Main,Town,AZ,00042","2026-10-01"]);
for(const filter of ["0","1","3","both","review"])assert.equal(ui.matchingOriginalRows([sample],filter,"2").length,1);
for(const filter of ["2","4"])assert.equal(ui.matchingOriginalRows([sample],filter,"2").length,0);
assert.equal(ui.matchingOriginalRows([sample],"both","3").length,0);
assert.throws(()=>ui.originalNursingValues(provider,{...a,family:fire},385));
for(const code of [0,256,1,418683*256+1,257.1,"257"])assert.throws(()=>ui.originalNursingValues(provider,a,code));
const [head,out]=ui.originalExport(provider,[sample],health);
assert.equal(head.length,out.length);
assert.equal(out[24],11);
assert.equal(out[25],"r5ix-sfxw");
assert(out[29].includes("position=1"));
assert.equal(ui.originalExport(provider,[sample],fire).length,1);
if(!process.argv[2]){console.log("Original fields and filters PASS");process.exit(0)}
const sha=data=>crypto.createHash("sha256").update(data).digest("hex");
function load(file,hash){
 const raw=fs.readFileSync(path.join(root,"web",file));
 assert.equal(sha(raw),hash);
 return JSON.parse(raw)
}
const doc=load("cms-nursing-original/citations.json",ui.originalNursingHash);
const pack=load("cms-nursing-regulatory/manifest.json",ui.nursingRegulatoryPin);
const directory=new Map(load("public-directory/nursing.json",pack.directory_sha256).records.map(r=>[r.ccn,r]));
const line=(values,header=false)=>values.map((v,i)=>header||i<6||/[",\r\n]/.test(v)?'"'+v.replaceAll('"','""')+'"':v).join(",")+"\r\n";
for(const s of [health,fire]){
 const [,hash,,total]=ui.nursingRegulatorySources[s],rows=new Array(total+1);
 rows[0]=line(ui.originalColumns(s),true);
 for(const [id,pin] of Object.entries(pack.shards)){
  const bucket=load("cms-nursing-regulatory/shards/"+id+".json",pin.sha256);
  for(const [ccn,records] of Object.entries(bucket.records)){
   const input=records[s].map((row,i)=>({family:s,position:i+1,row}));
   for(const item of ui.originalRows(directory.get(ccn),records,input,doc)){
    assert.equal(rows[item.ordinal],undefined);
    rows[item.ordinal]=line(item.values)
   }
  }
 }
 assert.equal(sha(rows.join("")),hash);
 console.log(s,total,"original product column mapping PASS")
}
