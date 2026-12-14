import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import vm from 'node:vm';

const root=new URL('../web/',import.meta.url), js=await fs.readFile(new URL('../product/product.js',import.meta.url),'utf8');
const read=async(p,sha)=>{const raw=await fs.readFile(new URL(p,root));assert.equal(crypto.createHash('sha256').update(raw).digest('hex'),sha,p);return JSON.parse(raw)};
const cp='08f95d8bd09de10ec3ddadae458892e91ffa4c5952e40ad68f0aa780c851cb6d',np='ba5a4841dd413564b90a82e3d41377dd16b889e58a75dfcb7430803a47ee5b9a';
const [reg,man]=await Promise.all([read('cms-certification/manifest.json',cp),read('cms-public-certification-notices/manifest.json',np)]);
const {rows}=await read('cms-public-certification-notices/shards/notices.json',man.shards.notices.sha256);
const source=reg.sources.clia, facts=new Map(), shard=new Map(), keyfn=/^[0-9]{2}D[0-9]{7}$/;
const begin=js.indexOf('function cliaNoticeKey('),end=js.indexOf('async function appendRegistryCliaNotices(',begin);
assert.ok(begin>=0&&end>begin);
const lookup=vm.runInNewContext(js.slice(begin,end)+';cliaRegistryNoticeRows',{certificationSources:{clia:[null,source.source_sha256]},certificationPin:cp,publicNoticeSource:man.source.source_sha256,cliaSurveyKey:k=>typeof k==='string'&&keyfn.test(k)});
for(const x of rows)if(x[6]==='clia_registry_candidate'){
 const [set,o,key,st]=x[7];assert.equal(set,'clia');assert.equal(x[3],st);assert.equal(x[8],null);
 const bucket='clia-'+String([...key].reduce((s,c)=>s+c.charCodeAt(0),0)%128).padStart(3,'0');
 if(!shard.has(bucket))shard.set(bucket,await read('cms-certification/shards/'+bucket+'.json',reg.shards[bucket].sha256));
 const item=shard.get(bucket).records[key];
 assert.deepEqual(item.record.slice(0,2),[o,st]);assert.equal(item.directory_candidates.length,0);
 if(!facts.has(key))facts.set(key,{item,sourceRows:[]});facts.get(key).sourceRows.push(x);
}
let wrong=0, duplicates=0, sameDate=0, checked=0;
for(const [key,{item,sourceRows}] of facts){
 const id=x=>x[0];
 const expected=sourceRows.slice().sort((a,b)=>a[0]-b[0]).sort((a,b)=>b[1].localeCompare(a[1])).map(id);
 const got=lookup(rows,key,item,source,man.source);assert.deepEqual(Array.from(got,id),expected);checked+=got.length;
 if(got.length>1)duplicates++;if(got.length>1&&new Set(Array.from(got,x=>x[1])).size===1)sameDate++;
 for(const x of sourceRows){
  for(const [j,val] of [[0,'qies'],[1,x[7][1]+1],[2,key.slice(0,9)+(key.at(-1)==='9'?'8':'9')],[3,'ZZ']]){
   let y=structuredClone(x);y[7][j]=val;assert.equal(lookup([y],key,item,source,man.source).length,0);wrong++;
  }
  for(const [j,val] of [[3,'ZZ'],[6,'registry_and_directory_candidate'],[8,['qies',x[3],key]]]){
   let y=structuredClone(x);y[j]=val;assert.equal(lookup([y],key,item,source,man.source).length,0);wrong++;
  }
 }
 for(const field of ['certification_manifest_sha256','source_sha256','certification_period']){
  assert.equal(lookup(rows,key,item,source,{...man.source,[field]:'mismatched'}),null);wrong++;
 }
 assert.equal(lookup(rows,key,item,{...source,source_sha256:'incorrect'},man.source),null);wrong++;
}
assert.deepEqual([facts.size,checked,duplicates,sameDate,wrong],[136,145,9,5,1559]);
console.log(JSON.stringify({verified_registry_keys:facts.size,verified_notice_rows:checked,multiple_notices:duplicates,same_date_preserved:sameDate,negative_controls:wrong}));
