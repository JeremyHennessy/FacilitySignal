import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync} from 'node:fs';
import {join} from 'node:path';
const [root,candidate,sealed,baseline]=process.argv.slice(2);
const web=join(root,'web');
const read=p=>readFileSync(join(web,p));
const parse=p=>JSON.parse(read(p));
const sha=b=>createHash('sha256').update(b).digest('hex');
const dataFile='cms-nursing-regulatory/manifest.json';
const pin='509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948';
assert.equal(sha(read(dataFile)),pin);
const m=parse(dataFile);
const old=readFileSync(baseline,'utf8');
const match=old.match(/const systemTopics=(\{[^]*?\n\});/);
assert.ok(match);
const props=new Function('return '+match[1])();
const groups=Object.fromEntries(Object.entries(props).map(([k,v])=>[k,v[1]]));
assert.equal(Object.keys(groups).length,17);assert.equal(new Set(Object.values(groups).flat()).size,69);
const inversions=new Map(Object.entries(groups).flatMap(([k,vs])=>vs.map(v=>[v,k])));
const oldIndexes={}, clinical=new Map(), clinicCounts={first:'9999-12-31',last:'0000-00-00',rows:0,providerKeys:new Set()};
let sourceRows=0;
function put(k,id,day){
 const q=oldIndexes[k]??={first:day,last:day,providers:new Set(),rows:0};
 q.rows++;q.first=q.first<day?q.first:day;q.last=q.last>day?q.last:day;q.providers.add(id);
}
for(const [bucket,item] of Object.entries(m.shards)){
 const bytes=read('cms-nursing-regulatory/shards/'+bucket+'.json');
 assert.equal(sha(bytes),item.sha256);assert.equal(bytes.length,item.bytes);
 const state=bucket.split('-')[0],rec=JSON.parse(bytes);
 assert.equal(rec.bucket,bucket);
 for(const [ccn,group] of Object.entries(rec.records)){
  const id=state+':'+ccn;
  for(const family of ['fire_citations','health_citations'])for(let i=0;i<group[family].length;i++){
   sourceRows++; const row=group[family][i],day=row[0],tag=row[2],topic=inversions.get(tag);
   if(topic){assert.equal(family,tag[0]==='F'?'health_citations':'fire_citations');for(const k of [tag,topic,'any_selected_tag'])put(k,id,day);}
   if(tag==='F0880'){
    assert.equal(family,'health_citations');
    const rows=clinical.get(state)??new Map();rows.set(ccn+':'+(i+1),row);clinical.set(state,rows);
    clinicCounts.rows++;clinicCounts.providerKeys.add(id);
    clinicCounts.first=clinicCounts.first<day?clinicCounts.first:day;clinicCounts.last=clinicCounts.last>day?clinicCounts.last:day;
   }
  }
 }
}
assert.equal(sourceRows,619069);assert.equal(clinicCounts.rows,24413);assert.equal(clinicCounts.providerKeys.size,12011);
assert.equal(clinicCounts.first,'2018-01-04');assert.equal(clinicCounts.last,'2026-09-17');
for(const q of Object.values(oldIndexes))q.providers=q.providers.size;
assert.equal(oldIndexes.any_selected_tag.rows,137541);
writeFileSync(sealed,JSON.stringify({nursing_infrastructure_and_operating_periods_20261214:{evidence:{public_tag_review:{groups,selected:oldIndexes}}}}));
function inspectCode(source){
 const src=readFileSync(source,'utf8').split('window.addEventListener("hashchange"')[0];
 let sabotage=false;
 const fake=async u=>{assert.ok(u.startsWith('../web/'));const p=u.slice(7).split('?')[0];return new Response(sabotage&&p.startsWith('cms-nursing-regulatory/shards/AK')?'{}':read(p));};
 const z=new Function('document','fetch',src+'\nbaseline={manifest:'+read('public-directory/manifest.json').toString()+'};return {systemFilters,systemCohort,systemExport,systemTopics,systemTagLabels,nursingIssueTopics,issueTagLabels,issueFollowUp,directory,key,cache};')({getElementById:()=>null},fake);
 return {z,setSabotage(v){sabotage=v;}};
}
const {z,setSabotage}=inspectCode(candidate);const topics=Object.fromEntries(Object.entries(z.systemTopics).map(([k,v])=>[k,v[1]]));
assert.deepEqual(topics,groups);
assert.deepEqual(z.nursingIssueTopics.infection_control[1],['F0880']);assert.equal(Object.keys(z.nursingIssueTopics).length,18);
assert.equal(Object.hasOwn(z.systemTagLabels,'F0880'),false);
assert.match(z.issueTagLabels.F0880,/Infection prevention/);
assert.match(z.issueFollowUp.infection_control,/does not establish a water problem/);
const sig=new AbortController().signal,dir=await z.directory('nursing',sig),states=new Set(dir.map(x=>x.state));
const f=(state,topic='infection_control',tag)=>z.systemFilters({context:'nursing-systems',state,topic,...(tag?{tag}:{})},states);
assert.throws(()=>f('AK','sprinkler','F0880'));assert.throws(()=>f('AK','infection_control','K0351'));
const ak=dir.filter(r=>r.state==='AK');
setSabotage(true);await assert.rejects(z.systemCohort(ak,f('AK'),sig));setSabotage(false);z.cache.clear();
let matched=0, groupsRun=0;
for(const state of states){
 const providers=dir.filter(r=>r.state===state),filter=f(state),h=await z.systemCohort(providers,filter,sig);
 const selected=providers.filter(r=>h.has(z.key(r))),[head,...rows]=z.systemExport(selected,h,filter);
 const refs=new Map(clinical.get(state)??[]);
 assert.ok(head.includes('issue_topic'));assert.ok(!head.includes('infrastructure_topic'));
 for(const r of rows){
  const get=k=>r[head.indexOf(k)];
  const ccn=get('ccn'),pos=get('position_in_provider_family');
  const original=refs.get(ccn+':'+pos);
  assert.ok(original);
  assert.equal(get('state'),state);assert.equal(get('family'),'health_citations');
  assert.equal(get('issue_topic'),'Infection prevention and control');
  assert.deepEqual(r.slice(13,23),original);
  const parsed=new URL(get('finding_url'));assert.equal(parsed.origin,'https://jeremyhennessy.github.io');
  const url=new URLSearchParams(parsed.hash.split('?')[1]);
  for(const [key,value] of Object.entries({ccn,state,position:String(pos),family:'health_citations',saved_tag:'F0880',pack:pin}))assert.equal(url.get(key),value);
  assert.equal(url.has('return'),false);
  refs.delete(ccn+':'+pos);matched++;
 }
 assert.equal(refs.size,0);
 z.cache.clear();groupsRun++;
}
assert.equal(matched,24413);assert.equal(groupsRun,53);
console.log(JSON.stringify({auditedShards:Object.keys(m.shards).length,sourceRows,propertyRows:oldIndexes.any_selected_tag.rows,clinicalRows:matched,clinicalProviderKeys:clinicCounts.providerKeys.size,groupsRun,first:clinicCounts.first,last:clinicCounts.last,wrongTagPairRejected:true,corruptedShardRejected:true},null,2));
