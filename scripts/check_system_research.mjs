import {readFileSync} from "node:fs";
import {join} from "node:path";
import assert from "node:assert/strict";
const [file,web,util]=process.argv.slice(2);
const src=readFileSync(file,"utf8").split('window.addEventListener("hashchange"')[0];
const actual=JSON.parse(readFileSync(util,"utf8")).nursing_infrastructure_and_operating_periods_20261214.evidence.public_tag_review;
let sabotage=false;
async function get(url){
 assert.ok(url.startsWith("../web/")&&!url.slice(7).includes(".."));
 let name=url.slice(7).split("?")[0];
 return new Response(sabotage&&name.includes("shards/AZ-")?"{}":readFileSync(join(web,name)));
}
const ctx=new Function("document","fetch",src+'\nbaseline={manifest:'+readFileSync(join(web,"public-directory/manifest.json"),'utf8')+'};return {systemFilters,systemCohort,systemMatches,systemExport,systemTopics,systemTagLabels,directory,nursingRegulatoryBucket,key,cache};')({getElementById:()=>null},get);
const {systemFilters,systemCohort,systemMatches,systemExport,systemTopics,systemTagLabels,directory,nursingRegulatoryBucket,key,cache}=ctx;
const sig=new AbortController().signal;
const dir=await directory('nursing',sig),states=new Set(dir.map(r=>r.state)),summary={},all=new Set();
const options=(state,topic,extra={})=>systemFilters({context:"nursing-systems",state,topic,...extra},states);
for(const x of [{tag:"K0521"},{from:"2026-02-30"},{from:"2026-04-02",to:"2026-04-01"},{state:"zz"},{topic:"__proto__"},{page:"0"},{correction:"not_real"},{severity:"0"},{min:"-1"},{unknown:"x"}])assert.throws(()=>options("AZ","sprinkler",x));
assert.deepEqual(Object.fromEntries(Object.entries(systemTopics).map(([k,v])=>[k,v[1]])),actual.groups);
assert.deepEqual(Object.keys(systemTagLabels).sort(),Object.values(actual.groups).flat().sort());
const record=(k,r,day)=>{let v=summary[k]??={rows:0,providers:new Set(),first:day,last:day};v.rows++;v.providers.add(key(r));if(v.first>day)v.first=day;if(v.last<day)v.last=day};
const rows=dir.filter(r=>r.state==="AZ");
sabotage=true;await assert.rejects(systemCohort(rows,options("AZ","sprinkler"),sig),/edition changed/);sabotage=false;
for(const state of states){
 const providers=dir.filter(r=>r.state===state);
 const byKey=new Map(providers.map(r=>[key(r),r]));
 for(const topic of Object.keys(systemTopics)){
  const f=options(state,topic),hits=await systemCohort(providers,f,sig);
  const matches=providers.filter(r=>hits.has(key(r)));
  const [headers,...csv]=systemExport(matches,hits,f);
  const observed=[];
  for(const [id,list] of hits){
   const r=byKey.get(id);
   assert.equal(state,r.state);
   assert.ok(list.length);
   let last="9999-12-31";
   for(const {row,family,position} of list){
    assert.ok(position>=1&&last>=row[0]);last=row[0];
    assert.ok(actual.groups[topic].includes(row[2]));
    assert.equal(family,row[2][0]==="F"?"health_citations":"fire_citations");
    for(const k of [row[2],topic,"any_selected_tag"])record(k,r,row[0]);
    const id2=[id,family,position].join(":");
    assert.ok(!all.has(id2));all.add(id2);observed.push(id2);
   }
  }
  assert.equal(csv.length,observed.length);
  for(const data of csv){
   assert.equal(data.length,headers.length);const get=k=>data[headers.indexOf(k)];
   const pos=get("position_in_provider_family"),ccn=get("ccn"),family=get("family");
   const r=byKey.get("nursing:"+state+":"+ccn);assert.equal(get("provider"),r.name);
   assert.equal(get("state"),state);assert.equal(get("directory_edition"),r.release);
   const v=new URL(get("finding_url")),q=new URLSearchParams(v.hash.split("?")[1]);
   assert.equal(v.origin,'https://jeremyhennessy.github.io');
   assert.equal(q.get("saved_tag"),get("tag"));assert.equal(q.get("pack"),get("public_pack_sha256"));
   for(const [k,v] of Object.entries({position:pos,ccn,state,family}))assert.equal(q.get(k),String(v));
   const bucket=nursingRegulatoryBucket(ccn,state);
   const pack=cache.get([...cache.keys()].find(k=>k.startsWith("cms-nursing-regulatory/shards/"+bucket+".json")));
   assert.deepEqual(data.slice(13,23),pack.records[ccn][family][pos-1]);
  }
 }
 if(state==="AZ"){
  const f=options("AZ","heating_and_ventilation",{from:"2024-03-28",to:"2024-03-28",tag:"K0521"});
  const one=await systemCohort(providers.filter(r=>r.ccn==="035070"),f,sig);
  assert.equal(one.size,1);assert.equal(one.get("nursing:AZ:035070")[0].position,3);
 }
 cache.clear();
}
for(const k of Object.keys(summary))summary[k].providers=summary[k].providers.size;
assert.deepEqual(summary,actual.selected);
console.log(JSON.stringify({states:states.size,tags:Object.keys(systemTagLabels).length,topics:Object.keys(systemTopics).length,scope:summary.any_selected_tag,verifiedExportPositions:all.size}));
