const fs=require("node:fs"),assert=require("node:assert/strict"),crypto=require("node:crypto"),vm=require("node:vm");
const root=(process.argv[3]||".")+"/",j=fs.readFileSync(process.argv[2]||"product/product.js","utf8");
const a=j.slice(j.indexOf("function nursingRegulatoryRowMatches"),j.indexOf("async function nursingPenaltyDetail"));
const pin="509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948";
const ss=(h)=>crypto.createHash("sha256").update(h).digest("hex");
const m0=fs.readFileSync(root+"manifest.json");assert.equal(ss(m0),pin);const m=JSON.parse(m0);
const vmc=vm.runInNewContext(a+";({nursingPenaltyQuery,exactNursingPenaltyRow,nursingPenaltyPath,nursingRegulatoryRowMatches})",{
 URLSearchParams,sourcePins:{nursing:[null,m.release]},nursingRegulatoryPin:pin,regulatoryCell:(k,v)=>k==="reported_fine_usd"?new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:0}).format(v):String(v), route:(v,p)=>"#"+v+"?"+new URLSearchParams(Object.fromEntries(Object.entries(p).filter(([,v])=>v!==undefined&&v!==null&&v!=="")))
});
let nodes=0,ord=0,denial=0,fines=0,refused=0;const all=new Set();
for(const bucket of ["AZ-3","AZ-7","IL-0","IL-3","IL-4","TX-4","TX-3","IL-1"]){
 const b=fs.readFileSync(root+bucket+".json");assert.equal(ss(b),m.shards[bucket].sha256);assert.equal(b.length,m.shards[bucket].bytes);const d=JSON.parse(b);
 for(const [ccn,{penalties:rows}] of Object.entries(d.records)){
  nodes++;for(const x of rows){
   assert(!all.has(x[0]));all.add(x[0]);ord++;if(x[2]==="Fine")fines++;if(x[2]==="Payment Denial")denial++;
   const p=vmc.nursingPenaltyPath({state:bucket.slice(0,2),ccn},x,m,x[2].toLowerCase(),"#portfolio-evidence?source=nursing&enforcement=1"),q=new URLSearchParams(p.split("?")[1]);
   const match=vmc.nursingPenaltyQuery(q);assert(match);assert.equal(match.ccn,ccn);assert.equal(match.ordinal,String(x[0]));
   assert.equal(vmc.exactNursingPenaltyRow(rows,x[0]),x);
   assert(vmc.nursingRegulatoryRowMatches(x,m.sources.penalties.fields,x[2].toLowerCase()));
   for(const k of ["ccn","state","ordinal","pack","edition","origin","q"]){const t=new URLSearchParams(q);t.append(k,t.get(k));assert.equal(vmc.nursingPenaltyQuery(t),null);refused++}
   for(const [k,v] of [["ccn","35092"],["state","az"],["ordinal","-1"],["edition","2026-10-29"],["pack","f".repeat(64)],["unknown","x"]]){const t=new URLSearchParams(q);t.set(k,v);assert.equal(vmc.nursingPenaltyQuery(t),null);refused++}
   assert.equal(vmc.exactNursingPenaltyRow(rows,99999999),null);assert.equal(vmc.exactNursingPenaltyRow(rows.concat([x]),x[0]),null);refused+=2;
  }
 }
}
const d=JSON.parse(fs.readFileSync(root+"AZ-3.json"));assert.deepEqual(d.records["035092"].penalties[0],[99,"2025-11-06","Fine","137075",8278,null,null,"2026-10-01"]);
console.log(JSON.stringify({keys:nodes,rows:ord,fines,denials:denial,refused}));
