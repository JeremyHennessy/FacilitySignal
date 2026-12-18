import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const path=process.argv[2]||'product/product.js';
const boot='window.addEventListener("hashchange"';
const code=readFileSync(path,'utf8');
assert.equal(code.split(boot).length,2);
const {cliaEarlierTagRows,cliaEarlierTagExport,cliaSurveySource}=new Function("document",code.split(boot)[0]+';return {cliaEarlierTagRows,cliaEarlierTagExport,cliaSurveySource};')({getElementById:()=>null});
const anchor={state:"LA",clia:"19D0463291",event:"NOW",date:"2021-01-01",edition:cliaSurveySource};
const row=(o,{state="LA",lab="19D0463291",event="OLD",date="2020-01-03",tag="D5401",kind="nonmemo_tag",qual="qualified_postal_code"}={})=>[o,lab,event,date,tag,kind,state,qual,"registry_state_mismatch",null];
const anchorRows=[row(11,{date:anchor.date,event:anchor.event}),row(12,{date:anchor.date,event:anchor.event,tag:"D0000",kind:"memo"})];
const prior=[row(2),row(3),row(4,{event:"NEWER",date:"2020-11-01"}),row(5,{lab:"19D0000001"}),row(6,{state:"MO"}),row(7,{date:anchor.date}),row(8,{date:"2022-01-01"}),row(9,{tag:"D5555"}),row(10,{tag:"D0000",kind:"memo"}),row(13,{qual:"bad"}),...anchorRows];
const initial=JSON.stringify({anchorRows,prior});
const earlier=cliaEarlierTagRows(prior,anchor,anchorRows);
assert.deepEqual(earlier.map(x=>x[0]),[4,2,3]);
assert.equal(JSON.stringify({anchorRows,prior}),initial);
assert.deepEqual(cliaEarlierTagRows(prior,anchor,[anchorRows[1]]),[]);
assert.deepEqual(cliaEarlierTagRows(prior,{...anchor,edition:"0".repeat(64)},anchorRows),[]);
const csv=cliaEarlierTagExport({source:{source_id:"mock",source_capture:"2026-01-01T01:00:00Z"}},anchor,earlier);
assert.deepEqual(csv.slice(1).map(row=>row.slice(3,8)),[["NOW","2021-01-01",4,"19D0463291","NEWER"],["NOW","2021-01-01",2,"19D0463291","OLD"],["NOW","2021-01-01",3,"19D0463291","OLD"]]);
assert.equal(csv[0].length,csv[1].length);
console.log('PASS exact earlier CLIA scope, stable duplicate observations, memo and same-day exclusions, exact source CSV');

if(process.argv[3]){
 const root=process.argv[3], read=name=>readFileSync(root+'/'+name);
 const manifest=JSON.parse(read('manifest.json'));
 const offlineFetch=async url=>{
  const path=new URL(url,'https://candidate.example/').pathname;
  const rel=path.match(/^\/web\/cms-qcor-clia\/(manifest\.json|shards\/[A-Z]{2}\.json)$/)?.[1];
  assert.ok(rel,path);return new Response(read(rel));
 };
 const api=new Function("document","fetch","manifest",code.split(boot)[0]+
  ';baseline={manifest:{jurisdictions:Object.keys(manifest.shards)}};return {cliaSurveyManifest,cliaSurveyShard,cliaExactRowRef,cliaEarlierTagRows,cliaEarlierTagExport};'
 )({getElementById:()=>null},offlineFetch,manifest);
 const signal=new AbortController().signal, m=await api.cliaSurveyManifest(signal);
 let rows=0,groups=0,groupsWithPrior=0,links=0,fixtureSeen=false;
 for(const st of Object.keys(m.shards)){
  const shard=await api.cliaSurveyShard(m,st,signal), labs=new Map();
  for(const row of shard){if(!labs.has(row[1]))labs.set(row[1],[]);labs.get(row[1]).push(row);}
  for(const a of labs.values()){
   const g=new Map();
   for(const row of a){const k=JSON.stringify(row.slice(1,4));if(!g.has(k))g.set(k,[]);g.get(k).push(row);}
   for(const set of g.values()){
    const anchor=api.cliaExactRowRef(set[0]), earlier=api.cliaEarlierTagRows(a,anchor,set);
    groups++;rows+=set.length;links+=earlier.length;groupsWithPrior+=earlier.length>0;
    assert.ok(earlier.every(r=>r[1]===anchor.clia&&r[6]===anchor.state&&r[3]<anchor.date&&r[5]==='nonmemo_tag'));
    if(st==='AK'&&anchor.event==='WFWY11'&&anchor.clia==='02D0663791'&&anchor.date==='2021-11-07'){
     assert.deepEqual(api.cliaEarlierTagRows(shard,anchor,set).map(x=>x[0]),[4856,4859]);
     assert.deepEqual(api.cliaEarlierTagExport(m,anchor,earlier).slice(1).map(x=>x[5]),[4856,4859]);
     fixtureSeen=true;
    }
   }
  }
 }
 assert.equal(fixtureSeen,true);
 assert.deepEqual({groups,rows,groupsWithPrior,links},{groups:82873,rows:187643,groupsWithPrior:6239,links:18400});
 console.log(JSON.stringify({states:Object.keys(m.shards).length,rows,groups,groupsWithPrior,links}));
}
