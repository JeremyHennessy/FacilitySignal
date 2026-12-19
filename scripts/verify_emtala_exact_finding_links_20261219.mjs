import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import crypto from "node:crypto";
const [candidate,root]=process.argv.slice(2);
const source=fs.readFileSync(candidate,"utf8"),lines=source.split("\n");
const line=tag=>{const r=lines.find(l=>l.startsWith(tag));assert.ok(r,tag);return r};
const fn=tag=>{
 const i=source.indexOf("function "+tag+"("),e=source.indexOf("\n}",i);
 assert.ok(i>=0&&e>=0,tag);return source.slice(i,e+2)
};
const manifestBytes=fs.readFileSync(path.join(root,"manifest.json")),m=JSON.parse(manifestBytes);
const sha=b=>crypto.createHash("sha256").update(b).digest("hex");
assert.equal(sha(manifestBytes),"3f031da1b74a89b68b8c234f8833fe80f9010e4ed21cc60d96f2288778757713");
const node=(type,_cls,title)=>({type,title,dataset:{},children:[],append(...a){this.children.push(...a)},replaceChildren(...a){this.children=a},setAttribute(){}});
const add=(r,...a)=>{r.append(...a);return r};
const ctx={URL,URLSearchParams,location:{href:"https://example.org/FacilitySignal/product/?utm_source=review#facility?return=old"},emtalaFields:m.source.fields,
 emtalaLabels:m.source.fields,node,add,panel:(t,...a)=>add(node("section",null,t),...a),table:()=>node("table"),controls:()=>node("div"),facts:()=>node("dl"),
 link:()=>node("a"),button:()=>node("button"),provenance:()=>node("p"),need:(x,t)=>{if(!x)throw Error(t)},
 csv:()=>{},n:String,sourceLabel:s=>s};
const primitives=[line("function route("),line("const emtalaSource="),...["emtalaExactQuery","emtalaExactPath","emtalaFindingUrl","emtalaSelectedFinding","emtalaExactRows","emtalaSourceCsv","renderEmtalaExactEvent"].map(fn)];
const date=lines.find(l=>/^const fiscalDate\b/.test(l))??fn("fiscalDate");
Object.assign(ctx,vm.runInNewContext([...primitives,date,";({emtalaExactQuery,emtalaExactPath,emtalaFindingUrl,emtalaSelectedFinding,emtalaExactRows,emtalaSourceCsv,renderEmtalaExactEvent})"].join("\n"),ctx));
const ords=new Set(), observedEvents=new Map(), qualifiedGroups=new Set(); let count=0, keys=0, misses=0, samples=0;
for(const [bucket,pin] of Object.entries(m.shards)){
 const file=fs.readFileSync(path.join(root,"shards",bucket+".json")),pack=JSON.parse(file);
 assert.equal(sha(file),pin.sha256); assert.equal(file.length,pin.bytes); assert.equal(pack.bucket,bucket);
 const state=bucket.split("-")[0];let local=0;
 for(const [ccn,r] of Object.entries(pack.records)){
  keys++;
  const out=ctx.emtalaSourceCsv(ccn,state,"historical association",m,r.rows);
  assert.equal(out[0].at(-1),"exact_finding_url");assert.equal(out.length,r.rows.length+1);
  for(const [i,row] of r.rows.entries()){
   const url=new URL(out[i+1].at(-1));
   assert.equal(url.search,"");assert.equal(url.pathname,"/FacilitySignal/product/");
   assert.equal(url.hash.split("?")[0],"#emtala-regulatory");
   const params=new URLSearchParams(url.hash.split("?")[1]),q=ctx.emtalaExactQuery(params);
   assert.equal(q.ordinal,String(row[0]));assert.equal(q.ccn,ccn);assert.equal(q.state,state);
   assert.equal(q.edition,pack.source_sha256);assert.equal(q.event,row[1]);assert.equal(q.date,row[2]);
   assert.equal(ctx.emtalaSelectedFinding(ctx.emtalaExactRows(r,q),q),row);
   assert.ok(!ords.has(q.ordinal));ords.add(q.ordinal);
   assert.deepEqual(Array.from(out[i+1].slice(7,-1)),row);
   const g=[state,ccn,row[1],row[2]].join(":");qualifiedGroups.add(g);
   const occurrences=observedEvents.get(row[1])??new Set();occurrences.add(g);observedEvents.set(row[1],occurrences);
   if(i===0&&samples<12){
    const sec=node("section");ctx.renderEmtalaExactEvent(sec,q,r,m);
    assert.equal(sec.dataset.ready,"exact-event");assert.ok(sec.children.some(x=>x.id==="emtala-selected-finding"));samples++;
    const wrong={...q,ordinal:"99999999"},bad=node("section");
    ctx.renderEmtalaExactEvent(bad,wrong,r,m);
    assert.equal(bad.dataset.ready,"missing-finding");assert.ok(bad.children.every(x=>x.id!=="emtala-selected-finding"));misses++;
    const legacy=ctx.emtalaExactQuery(new URLSearchParams(ctx.emtalaExactPath(ccn,state,row).split("?")[1]));
    const plain=node("section");ctx.renderEmtalaExactEvent(plain,legacy,r,m);
    assert.equal(plain.dataset.ready,"exact-event");assert.ok(plain.children.every(x=>x&&x.id!=="emtala-selected-finding"));
    for(const fake of [u=>u.append("ordinal",q.ordinal),u=>u.set("ordinal","0"+q.ordinal),u=>u.set("edition","0".repeat(64))]){
     const changed=new URLSearchParams(params);fake(changed);assert.throws(()=>ctx.emtalaExactQuery(changed));misses++;
    }
   }
   count++;local++;
  }
 }
 assert.equal(local,pin.rows);
}
assert.equal(count,11772);assert.equal(keys,2665);assert.equal(qualifiedGroups.size,4822);
console.log(JSON.stringify({shards:Object.keys(m.shards).length,count,keys,qualifiedGroups:qualifiedGroups.size,reusedBareCodes:[...observedEvents.values()].filter(x=>x.size>1).length,samples,misses},null,2));
