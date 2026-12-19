import {readFileSync} from "node:fs";
import {join} from "node:path";
import {createHash} from "node:crypto";
import assert from "node:assert/strict";
const [file,web]=process.argv.slice(2);
const from=name=>readFileSync(join(web,name));
const base=JSON.parse(from("cms-nursing-regulatory/manifest.json"));
const expected=new Map();
for(const [bucket,seal] of Object.entries(base.shards)){
 const b=from("cms-nursing-regulatory/shards/"+bucket+".json");
 assert.equal(createHash("sha256").update(b).digest("hex"),seal.sha256);
 const state=bucket.slice(0,2);
 if(!expected.has(state))expected.set(state,new Map());
 for(const [ccn,rec] of Object.entries(JSON.parse(b).records)){
  for(const [ind,row] of rec.health_citations.entries())if(row[2]==="F0880"){
   const k=ccn+":"+(ind+1); assert.ok(!expected.get(state).has(k));expected.get(state).set(k,row);
  }
  assert.ok(rec.fire_citations.every(row=>row[2]!=="F0880"));
 }
}
const src=readFileSync(file,"utf8").split('window.addEventListener("hashchange"')[0];
const api=new Function("document","fetch",src+'\nbaseline={manifest:'+from("public-directory/manifest.json")+'};return {systemFilters,systemCohort,systemExport,systemTopics,directory,key,cache};')({getElementById:()=>null},async url=>{
 assert.ok(url.startsWith("../web/")&&!url.slice(7).includes(".."));
 return new Response(from(url.slice(7).split("?")[0]));
});
const sig=new AbortController().signal,dir=await api.directory("nursing",sig),states=new Set(dir.map(r=>r.state));
assert.ok(Object.values(api.systemTopics).every(x=>!x[1].includes("F0880")));
let match=0, populated=0;
for(const state of states){
 const providers=dir.filter(r=>r.state===state);
 const opts=api.systemFilters({context:"nursing-systems",state,topic:"infection_control"},states);
 const f=await api.systemCohort(providers,opts,sig);
 const [head,...rows]=api.systemExport(providers.filter(r=>f.has(api.key(r))),f,opts);
 assert.ok(head.includes("issue_topic")); assert.ok(!head.includes("infrastructure_topic"));
 const e=expected.get(state)??new Map();
 assert.equal(rows.length,e.size,state);
 if(e.size)populated++;
 const seen=new Set();
 for(const row of rows){
   const at=k=>row[head.indexOf(k)];
   const pos=Number(at("position_in_provider_family")), id=at("ccn")+":"+pos;
   assert.equal(at("state"),state); assert.equal(at("family"),"health_citations");
   assert.ok(!seen.has(id),id); seen.add(id);
   assert.deepEqual(row.slice(13,23),e.get(id));
   const link=new URL(at("finding_url")), q=new URLSearchParams(link.hash.split("?")[1]);
   assert.equal(q.get("saved_tag"),"F0880"); assert.equal(q.get("ccn"),at("ccn"));
   assert.equal(q.get("state"),state); assert.equal(q.get("position"),String(pos));
   assert.equal(q.get("family"),"health_citations"); assert.equal(q.get("pack"),at("public_pack_sha256"));
   match++;
 }
 api.cache.clear();
}
assert.equal(match,[...expected.values()].reduce((a,v)=>a+v.size,0));
console.log(JSON.stringify({scope:"all published nursing F0880 source rows",jurisdictions:states.size,with_rows:populated,exact_export_rows:match,property_topic_count:Object.keys(api.systemTopics).length}));
