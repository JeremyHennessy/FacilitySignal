import {readFileSync} from "node:fs";
import {join} from "node:path";
import assert from "node:assert/strict";
const root=process.argv[2];
const data=p=>readFileSync(join(root,"web",p));
const src=readFileSync(join(root,"product/product.js"),"utf8").split('window.addEventListener("hashchange"')[0];
let damage=true;
async function get(url){
 assert.ok(url.startsWith("../web/")&&!url.slice(7).includes(".."));
 const path=url.slice(7).split("?")[0];
 return new Response(damage&&path.includes("extension/shards/")?"{}":data(path));
}
const ctx=new Function("document","fetch",src+'\nbaseline={manifest:'+data("public-directory/manifest.json")+'};return {surveyRequest,surveyGroups,surveyFilter,surveyLink,surveyPopulation,surveyExport,browseFamilies,loadExtensionQcor,cache};')({getElementById:()=>null},get);
const {surveyRequest,surveyGroups,surveyFilter,surveyLink,surveyPopulation,surveyExport,browseFamilies,loadExtensionQcor,cache}=ctx;
const signal=new AbortController().signal;
await assert.rejects(surveyPopulation("FS-024",signal),/edition changed/);
damage=false;
await assert.rejects(surveyPopulation("FS-031",signal));
const manifest=JSON.parse(data("cms-qcor-extension/manifest.json")),out={};
for(const sid of browseFamilies){
 const rows=new Map(),expected=manifest.sources[sid].expected;
 for(const bucket of Object.keys(manifest.shards).filter(t=>t.startsWith(sid+"-"))){
  const all=JSON.parse(data("cms-qcor-extension/shards/"+bucket+".json"));
  for(const [ccn,v] of Object.entries(all.records))for(const row of v.rows){
   assert(!rows.has(row[0]));rows.set(row[0],[ccn,...row]);
  }
 }
 const groups=await surveyPopulation(sid,signal);
 const [header,...csv]=surveyExport(groups);
 assert.equal(groups.length,expected.events);assert.equal(csv.length,expected.rows);
 let suffixes=0;
 const refs=new Map();
 for(const line of csv){
  const [src,pin,capture,ccn,st,ordinal,event,day,kind,url]=line;
  assert.equal(line.length,header.length);assert.equal(src,sid);assert.equal(pin,manifest.sources[sid].source_sha256);
  assert.equal(capture,manifest.sources[sid].source_capture);assert.equal(st,"");
  assert.deepEqual(rows.get(ordinal),[ccn,ordinal,event,day,kind]);rows.delete(ordinal);
  const q=new URLSearchParams(new URL(url).hash.split("?")[1]),req=surveyRequest(q);
  assert.deepEqual(req.detail,{ccn,survey_id:event,survey_day:day,survey_pin:pin});
  assert.equal(req.filters.sid,sid);
  if(event.includes("-"))suffixes++;
  refs.set(url,(refs.get(url)||0)+1);
 }
 assert.equal(rows.size,0);assert.equal(refs.size,groups.length);
 const f=surveyRequest(new URLSearchParams({sid,browse:"surveys"})).filters;
 for(const g of groups){
  assert.equal(refs.get("https://jeremyhennessy.github.io/FacilitySignal/product/"+surveyLink(g,f)),g.rows.length);
  assert(surveyFilter(g,{...f,contains:g.event,from:g.day,to:g.day}));
  assert.equal(surveyFilter(g,{...f,kind:"memo"}),g.memos>0);
  assert.equal(surveyFilter(g,{...f,kind:"mixed"}),g.memos>0&&g.memos<g.rows.length);
  assert.equal(surveyFilter(g,{...f,kind:"nonmemo_tag"}),g.memos<g.rows.length);
 }
 const g=groups.find(x=>x.rows.length>1);
 const {record}=await loadExtensionQcor(sid,g.ccn,signal);
 assert.deepEqual(surveyGroups(sid,g.ccn,record.rows).find(x=>x.event===g.event&&x.day===g.day),g);
 const link=surveyLink(g,f);
 for(const bad of ["&sid="+sid,"&q=1","&asc_date="+g.day,"&page=0","&kind=x","&from=2025-02-31"]){
  assert.throws(()=>surveyRequest(new URLSearchParams(link.split("?")[1]+bad)));
 }
 assert.throws(()=>surveyRequest(new URLSearchParams(link.split("?")[1].replace(g.event,"wrong"))));
 assert.throws(()=>surveyRequest(new URLSearchParams(link.split("?")[1].replace(manifest.sources[sid].source_sha256,"bad"))));
 out[sid]={groups:groups.length,rows:csv.length,suffixed_rows:suffixes,multi_row_groups:groups.filter(x=>x.rows.length>1).length};
 cache.clear();
}
console.log(JSON.stringify(out));
