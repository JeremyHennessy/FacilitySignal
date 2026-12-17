import assert from "node:assert/strict";
import fs from "node:fs";
import crypto from "node:crypto";
import vm from "node:vm";
const text=fs.readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const start=text.indexOf("const hhaProviderTagKeys="),end=text.indexOf("function hhaObservationMatches(",start);
assert(start>0&&end>start);
const hash="6595a4aaa3cafe026be88ec94979c8eabfeca8171911381e4e377c0da9940e56";
const c=vm.createContext({hhaSurveySource:hash});
vm.runInContext(text.slice(start,end),c);
const P=p=>c.hhaProviderTagRef(new URLSearchParams(p));
const V=p=>({state:"AL",provider:"017000",tag:"G0682",edition:hash,...p});
assert.equal(P({state:"AL",q:"G0682"}),undefined);
assert.equal(P({...V(),kind:"nonmemo_tag"}),null);
assert.equal(P({...V(),row:"3"}),null);
assert.equal(P({...V(),tag:"%G0682"}),null);
assert.equal(P({...V(),provider:"17000"}),null);
assert.equal(P({...V(),state:"all"}),null);
assert.equal(P({...V(),edition:"0".repeat(64)}),null);
assert.equal(P(new URLSearchParams(V()).toString()+"&provider=017000"),null);
const ref=P(V());assert(ref);
const fixture=Array(30).fill(null);fixture[1]="AL";fixture[4]="017000";fixture[12]="G0682";fixture[24]="nonmemo_tag";fixture[27]=true;
assert(c.hhaProviderTagMatches(fixture,ref));
for(const [i,v] of [[1,"AK"],[4,"017016"],[12,"G0574"],[24,"memo"],[24,"unresolved_tag_kind"],[27,false]]){
 const altered=[...fixture];altered[i]=v;assert(!c.hhaProviderTagMatches(altered,ref));
}
assert(text.includes('provider:r.ccn,tag,edition:hhaSurveySource'));
if(process.argv[2]){
 const root=process.argv[2]+"/web/cms-qcor-hha-factual/";
 const m=JSON.parse(fs.readFileSync(root+"manifest.json"));
 const source=m.source.source_sha256;assert.equal(source,hash);
 let all=0,same=[],others=0;const scopes=new Map();
 for(const [state,pin] of Object.entries(m.shards)){
  const bytes=fs.readFileSync(root+"shards/"+state+".json");
  assert.equal(crypto.createHash("sha256").update(bytes).digest("hex"),pin.sha256);
  const {rows}=JSON.parse(bytes);assert.equal(rows.length,pin.rows);all+=rows.length;
  for(const x of rows){
   if(x[24]==="nonmemo_tag"&&x[27]&&x[12]){
    const p=P(V({state,provider:x[4],tag:x[12]}));
    assert(p&&c.hhaProviderTagMatches(x,p));
    const k=[state,x[4],x[12]].join(":");scopes.set(k,(scopes.get(k)||0)+1);
   }
   if(x[1]==="AL"&&x[24]==="nonmemo_tag"&&x[12]==="G0682"){
    if(c.hhaProviderTagMatches(x,ref))same.push(x[0]);else others++;
   }
  }
 }
 assert.equal(all,134770);assert.deepEqual(same,[3,4,15]);assert.equal(others,92);assert.equal(scopes.size,63159);
 console.log(JSON.stringify({all,scopes:scopes.size,same,excluded:others}));
}
