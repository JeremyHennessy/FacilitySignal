import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
const [script,root,expectedSha='8641ae79581a1530bf324056142b00439aeace65c87580812c048ff19ff0e6d8']=process.argv.slice(2);
assert.ok(script&&root,'usage: node FILE candidate/product.js restored/web');
const src=readFileSync(script,'utf8');
const digest=s=>createHash('sha256').update(s).digest('hex');
assert.match(expectedSha,/^[a-f0-9]{64}$/);
assert.equal(digest(src),expectedSha);
const boot='window.addEventListener("hashchange"';
assert.equal(src.split(boot).length,2);
let corrupt=null;
const mocks=async (u,{signal}={})=>{
 signal?.throwIfAborted();
 const path=new URL(u,'https://candidate.example/').pathname;
 const filename=path.match(/\/public-directory\/([a-z-]+\.json)$/)?.[1];
 assert.ok(filename,path);
 const bytes=readFileSync(join(root,'public-directory',filename));
 return new Response(filename===corrupt?Buffer.concat([bytes,Buffer.from(' ')]):bytes);
};
const runtime=()=>new Function('document','fetch',src.split(boot)[0]+`
 return {key,sourcePins,directory,validSaved,route,comparePortfolioDirectoryRecords,portfolioDirectoryReviewExport,
   assign:manifest=>baseline={manifest}};
`)({getElementById:()=>null},mocks);
const r=runtime();
const manifestBytes=readFileSync(join(root,'public-directory','manifest.json'));
assert.equal(digest(manifestBytes),'fa392edb9108636fd4c2293147c7832fc5734759a6524bc2cdb321c8958c343b');
const manifest=JSON.parse(manifestBytes);
r.assign(manifest);
const verified=new Map(), observed={};
for(const [source,[,edition,count,sha]] of Object.entries(r.sourcePins)){
 const file=readFileSync(join(root,'public-directory',source+'.json'));
 assert.equal(digest(file),sha);
 const original=JSON.parse(file).records;
 const actual=await r.directory(source,new AbortController().signal);
 assert.equal(original.length,count);assert.equal(actual.length,count);
 for(let i=0;i<count;i++){assert.equal(actual[i].ccn,original[i].ccn);assert.equal(actual[i].state,original[i].state);assert.equal(actual[i].name,original[i].name);}
 verified.set(source,{edition,records:new Map(actual.map(row=>[r.key(row),row]))});
 observed[source]={rows:count,edition,leadingZero:original.filter(row=>row.ccn.startsWith('0')).length};
}
const all=[...verified.values()].flatMap(x=>[...x.records.values()]);assert.equal(all.length,48004);
const project=(row,newValues={})=>{const {source,state,ccn,name,release}=row;return {source,state,ccn,name,release,...newValues};};
const checks={same:0,new_edition:0,different_name:0,same_edition_mismatch:0,unmatched:0,unavailable:0}, counts={withinCategoryMultipleStates:0,crossCategorySameStateAndId:0};
const categoryId=new Map(), stateId=new Map();
for(const row of all){
 const c=[row.source,row.ccn].join(':'), s=[row.state,row.ccn].join(':');
 if(categoryId.has(c)&&categoryId.get(c)!==row.state)counts.withinCategoryMultipleStates++;
 if(stateId.has(s)&&stateId.get(s)!==row.source)counts.crossCategorySameStateAndId++;
 categoryId.set(c,row.state);stateId.set(s,row.source);
 const alternate=manifest.jurisdictions.find(state=>state!==row.state && !verified.get(row.source).records.has(r.key({...row,state})));
 assert.ok(alternate);
 const inputs=[project(row),project(row,{release:'2001-01-01'}),project(row,{release:'2001-01-01',name:'Synthetic historical label'}),project(row,{name:'Synthetic historical label'}),project(row,{state:alternate})];
 assert.ok(inputs.every(r.validSaved)); const before=JSON.stringify(inputs);
 const expected=['same','new_edition','different_name','same_edition_mismatch','unmatched'];
 const result=r.comparePortfolioDirectoryRecords(inputs,verified);
 const out=r.portfolioDirectoryReviewExport(result).slice(1);
 assert.equal(JSON.stringify(inputs),before);
 for(let i=0;i<5;i++){
  assert.equal(result[i].status,expected[i]); checks[result[i].status]++;
  assert.equal(result[i].record,i===4?null:row);
  assert.deepEqual(out[i].slice(0,7),[row.source,inputs[i].state,row.ccn,inputs[i].release,inputs[i].name,row.release,i===4?'':row.name]);
 }
}
for(const source of verified.keys()){
 const isolated=runtime(); isolated.assign(manifest);corrupt=source+'.json';
 await assert.rejects(isolated.directory(source,new AbortController().signal),/requalification/);
 corrupt=null;
 const map=new Map(verified);map.delete(source);
 const row=[...verified.get(source).records.values()][0], other=all.find(x=>x.source!==source);
 const result=r.comparePortfolioDirectoryRecords([project(row),project(other)],map);
 assert.deepEqual(result.map(x=>x.status),['unavailable','same']);checks.unavailable++;
 assert.deepEqual(r.portfolioDirectoryReviewExport(result)[1].slice(5,7),['','']);
}
const sample=all.find(x=>x.source==='hospital'&&x.state==='AZ'&&x.ccn==='030094');assert.ok(sample);
const origin=r.route('portfolio',{source:sample.source,state:sample.state,directory_review:1});
const dossier=r.route('facility',{source:sample.source,state:sample.state,ccn:sample.ccn,return:origin});
assert.equal(new URL(dossier,'https://candidate.example/').hash.split('?')[0],'#facility');
assert.equal(new URLSearchParams(dossier.split('?')[1]).get('return'),origin);
console.log(JSON.stringify({total:all.length,observed,checks,counts,sample:{name:sample.name,origin,dossier}}));
