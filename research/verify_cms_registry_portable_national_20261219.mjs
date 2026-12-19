import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import crypto from "node:crypto";
const [candidate,root]=process.argv.slice(2);
if(!candidate||!root)throw Error("Usage: node check.mjs product/product.js restored/web/cms-certification");
const full=fs.readFileSync(candidate,"utf8");
const lines=full.split("\n");
const sha=b=>crypto.createHash("sha256").update(b).digest("hex");
const fn=name=>{const i=full.indexOf("function "+name+"(");
 if(i<0)throw Error("No candidate function "+name);
 for(const ending of ["\n}"]){const p=full.indexOf(ending,i);if(p>=0)return full.slice(i,p+2)}
 throw Error("Cannot delimit "+name)
};
assert.equal(sha(full),'52eddda8758c48ec7719be512aa8c3771db4ad618fa36488ca16ee3fbb83211c');
const definitions=[...["function route(","const certificationKey=","const certificationBucket=","const certificationFields=","const certificationLabels=","const certificationSources="].map(tag=>lines.find(l=>l.startsWith(tag))),...["registryPortableUrl","registryPortableRequest","renderCertification"].map(fn)].join("\n");
const manifestBytes=fs.readFileSync(path.join(root,"manifest.json"));
assert.equal(sha(manifestBytes),"08f95d8bd09de10ec3ddadae458892e91ffa4c5952e40ad68f0aa780c851cb6d");
const manifest=JSON.parse(manifestBytes);
const node=()=>({append(){},replaceChildren(){},dataset:{}});
const buttons={};let last;
const ctx={URL,URLSearchParams,location:{href:"https://example.org/FacilitySignal/product/?utm_source=warm&extra=do-not-copy#facility?return=old"},
 node,link:node,facts:node,table:node,controls:node,add:node,sourceLabel:s=>s,
 button:(title,action)=>{buttons[title]=action;return node()},csv:(name,rows)=>{last={name,rows}}};
Object.assign(ctx,vm.runInNewContext(definitions+'\n;({certificationBucket,registryPortableUrl,registryPortableRequest,renderCertification})',ctx));
const seen=new Map, stats={};let syntheticRejects=0,reference=null,fields=0;
for(const [bucket,pin] of Object.entries(manifest.shards)){
 const bytes=fs.readFileSync(path.join(root,"shards",bucket+".json"));
 assert.equal(bytes.length,pin.bytes);assert.equal(sha(bytes),pin.sha256);
 const pack=JSON.parse(bytes), ns=pack.registry, source=manifest.sources[ns], rows=Object.entries(pack.records);
 assert.equal(bucket,pack.bucket);assert.equal(source.source_sha256,pack.source_sha256);
 assert.equal(rows.length,pin.records);
 const statsN=stats[ns]??={shards:0,records:0,noDirectoryCandidate:0,negativeControls:0,exactCsvSample:false};statsN.shards++;
 const ords=seen.get(ns)??new Set();seen.set(ns,ords);
 for(const [key,item] of rows){
  const ord=item.record[0];assert.ok(!ords.has(ord));ords.add(ord);
  assert.equal(ctx.certificationBucket(ns,key),bucket);
  const url=new URL(ctx.registryPortableUrl(ns,key,source,item));
  assert.equal(url.pathname,"/FacilitySignal/product/");assert.equal(url.search,"");
  const hash=url.hash.split("?");assert.equal(hash[0],"#certification-registry");
  const sp=new URLSearchParams(hash[1]);
  assert.equal(sp.size,3);assert.equal(sp.get("registry"),ns);assert.equal(sp.get("key"),key);
  // Independently decode the link and compare raw ordinal and the original digest.
  const match=sp.get("record").split(".");
  assert.equal(match.length,2);assert.equal(match[0],pack.source_sha256);assert.equal(match[1],String(ord));
  const parsed=ctx.registryPortableRequest(sp,ns,key,manifest);
  assert.equal(parsed.edition,source.source_sha256);assert.equal(parsed.ordinal,ord);
  statsN.records++;if(!item.directory_candidates.length)statsN.noDirectoryCandidate++;
  if(!statsN.exactCsvSample||(ns==="iqies"&&key==="012306")){
    ctx.renderCertification(node(),ns,key,item,source);buttons["Export exact registry record"]();
    const [header,values]=last.rows;assert.equal(header.at(-1),"exact_registry_url");assert.equal(values.at(-1),url.href);
    assert.equal(values.length,header.length);for(let j=0;j<item.record.length;j++){assert.equal(values[4+j],item.record[j]);fields++}
    statsN.exactCsvSample=true;
    for(const edit of [z=>z.set("record","0".repeat(64)+"."+ord),z=>z.append("record",sp.get("record")),z=>z.append("return","#home"),z=>z.set("key","ZZ0000")]){
     const nope=new URLSearchParams(sp);edit(nope);assert.equal(ctx.registryPortableRequest(nope,ns,key,manifest),false);syntheticRejects++;statsN.negativeControls++;
    }
    if(key==="012306"&&ns==="iqies")reference={ordinal:ord,state:item.record[1],fieldCount:item.record.length};
  }
 }
}
assert.deepEqual(reference,{ordinal:2777,state:"AL",fieldCount:13});
console.log(JSON.stringify({manifest:sha(manifestBytes),distinctShards:Object.keys(manifest.shards).length,stats,total:Object.values(stats).reduce((n,s)=>n+s.records,0),checkedCsvFields:fields,syntheticRejects,reference},null,2));
