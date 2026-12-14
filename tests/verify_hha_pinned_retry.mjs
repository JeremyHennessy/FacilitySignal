import assert from "node:assert/strict";
import {createHash,webcrypto} from "node:crypto";
import {readFileSync} from "node:fs";
import {createContext,runInContext} from "node:vm";

const js=readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const exactStart=js.indexOf("async function exact("), exactEnd=js.indexOf("\n",exactStart);
const bodyStart=js.indexOf("function hhaSurveyUnavailable("), bodyEnd=js.indexOf("\nasync function appendHhaSurvey",bodyStart);
assert.ok(exactStart>=0&&exactEnd>exactStart&&bodyStart>=0&&bodyEnd>bodyStart);

const refStart=js.indexOf("const hhaSurveyRefKeys=");
const refEnd=js.indexOf("\nfunction renderHhaSurveyRows",refStart);
const exactSurveyRoute=refStart>=0;
const registryNavigation=js.slice(bodyStart,bodyEnd).includes("await appendExactSurveyRegistry(");
const edition=js.match(/\bhhaSurveySource="([a-f0-9]{64})"/)?.[1];
const fiscalDate=js.match(/\bfunction fiscalDate\(v\)\{[^\n]+/)?.[0];
if(exactSurveyRoute)assert.ok(refEnd>refStart&&edition&&fiscalDate,"exact route helper and pins");

const data='{"edition":"pinned"}', invalid='{"edition":"altered"}';
const sha=createHash("sha256").update(data).digest("hex");
const buffer=s=>new TextEncoder().encode(s).buffer;
const path="cms-qcor-hha-factual/shards/CA.json";
const responses=new Map();
const cache=new Map();
const fetches=[];
const x=createContext({
  need:(check,message)=>{if(!check)throw Error(message);},crypto:webcrypto,cache,ROOT:"/web/",TextDecoder,
  fetch:async (url,opts)=>{fetches.push({url,opts});const r=responses.get(opts.cache??"default");
    return {status:r.status,ok:r.status===200,arrayBuffer:async()=>buffer(r.payload)};},
});
runInContext(js.slice(exactStart,exactEnd),x);
const sig=new AbortController().signal;
responses.set("default",{status:200,payload:invalid});
responses.set("reload",{status:200,payload:invalid});
await assert.rejects(x.exact(path,sha,sig),/Source edition changed/);
assert.equal(cache.size,0);
await assert.rejects(x.exact(path,sha,sig,undefined,true),/Source edition changed/);
assert.equal(cache.size,0);
assert.equal(fetches[0].opts.cache,undefined);
assert.equal(fetches[1].opts.cache,"reload");
responses.set("reload",{status:503,payload:""});
await assert.rejects(x.exact(path,sha,sig,undefined,true),/Source unavailable/);
assert.equal(fetches.length,3,"HHA does not automatically retry 503");
responses.set("reload",{status:200,payload:data});
assert.equal((await x.exact(path,sha,sig,undefined,true)).edition,"pinned");
assert.equal(cache.size,1);
assert.equal(fetches[3].url,fetches[0].url,"same source path and pin on explicit retry");
assert.equal((await x.exact(path,sha,sig,undefined,true)).edition,"pinned");
assert.equal(fetches.length,4,"a previously verified in-process shard is still reused");

function researchFixture({fail=[false],fragment="#hha-regulatory?state=CA&q=057001"}={}) {
  const app={children:[],append(...els){this.children.push(...els);}};
  let renders=0;
  const calls=[];
  const registryCalls=[];
  const mk=(type,cls,t)=>({type,t,cls,dataset:{},isConnected:true,children:[],
    append(...els){this.children.push(...els);},replaceChildren(...els){this.children=els;},remove(){}});
  const manifest={source:{report_period:"period",certification_period:"period",report_url:"/source"},summary:{source_observations:1,field_presence:{qualified_ccn_literal:{null:0}}},shards:{CA:{rows:1}}};
  const row=Array(30).fill(null);row[0]=2;row[1]="CA";row[4]="057001";row[6]="State Agency";row[9]="2024-01-01";row[10]="GROUP-1";row[11]="qualified";row[24]="nonmemo_tag";row[25]="state";row[27]=true;
  const wrong=[...row];wrong[0]=3;wrong[6]="SA";const exactRows=[row,wrong];
  const h=createContext({app,serial:1,Object,URLSearchParams,location:{hash:fragment},hhaSurveySource:edition,hhaSurveyTitle:"Evidence",
    pagehead:(..._)=>mk("pagehead"),panel:(...els)=>{const a=mk("panel");a.append(...els);return a;},
    node:mk,link:(..._)=>mk("link"),route:()=>"/",n:String,facts:()=>mk("facts"),hhaSurveyLimit:()=>mk("limit"),hhaSurveyControls:()=>mk("controls"),
    hhaSurveyKinds:{nonmemo_tag:"Tag"},hhaSurveyAuthorities:{state:"State"},
    controls:()=>mk("controls"),add:(first,...other)=>{first.append(...other);return first;},
    need:(v,msg)=>{if(!v)throw Error(msg);},provenance:()=>mk("provenance"),button:(t,handler)=>({...mk("button",null,t),handler}),
    hhaSurveyManifest:async(s,reload)=>{calls.push(["manifest",reload]);return manifest;},
    hhaSurveyRows:async(m,st,s,reload)=>{calls.push(["rows",st,reload]);if(fail.shift()!==false)throw Error("unavailable");return [row];},
    hhaSurveyShard:async(m,st,s,reload)=>{calls.push(["shard",st,reload]);if(fail.shift()!==false)throw Error("unavailable");return exactRows;},
    renderHhaSurveyRows:(sec,m,rows,opts)=>{renders++;sec.append({...mk("rows"),count:rows.length,ordinals:Array.from(rows,r=>r[0]),exact:opts?.exactSurvey===true});},
    // The registry DOM/network helper is outside this extracted survey retry unit.
    // Its own identity/refusal oracle and full restored browser cases remain mandatory.
    appendExactSurveyRegistry:async(sec,view,ref,m,rows,signal,epoch)=>{
      registryCalls.push({view,state:ref.state,ccn:ref.ccn,event:ref.event,date:ref.date,reporter:ref.reporter,edition:ref.edition,ordinals:Array.from(rows,r=>r[0]),epoch,ready:sec.dataset.ready,sameManifest:m===manifest,aborted:signal.aborted});
    },
  });
  if(exactSurveyRoute)runInContext(fiscalDate+"\n"+js.slice(refStart,refEnd),h);
  runInContext(js.slice(bodyStart,bodyEnd),h);
  const controller=new AbortController();
  const start=()=>h.hhaSurveyResearch({state:"CA",q:"057001"},controller.signal,1);
  const sec=()=>app.children.find(c=>c.id==="hha-regulatory-history");
  const retry=()=>sec().children.find(c=>c.type==="button"&&c.t==="Retry home health verification");
  return {app,calls,registryCalls,controller,start,sec,retry,renders:()=>renders};
}
const a=researchFixture({fail:[true,false]});
await a.start();
assert.equal(a.sec().dataset.ready,"error");assert.equal(a.renders(),0);assert.equal(a.sec().dataset.jurisdiction,"CA");
await a.retry().handler();
assert.equal(a.sec().dataset.ready,"true");assert.equal(a.renders(),1);assert.equal(a.app.children.length,3);
assert.equal(a.sec().children.find(x=>x.type==="rows").count,1);assert.equal(a.retry(),undefined);
assert.deepEqual(a.calls,[["manifest",false],["rows","CA",false],["manifest",true],["rows","CA",true]]);
assert.deepEqual(a.registryCalls,[],"search retry must not invoke exact registry navigation");
const b=researchFixture({fail:[true,true]});
await b.start();await b.retry().handler();
assert.equal(b.renders(),0);assert.equal(b.sec().dataset.ready,"error");
assert.ok(b.retry(),"continued mismatched/failed bytes stay unavailable; retry is explicit");
const c=researchFixture({fail:[true,false]});
await c.start(); const old=c.retry();c.controller.abort();await old.handler();
assert.equal(c.renders(),0);assert.equal(c.calls.length,2,"obsolete route does not trigger a new request");
if(exactSurveyRoute){
  const key=new URLSearchParams({state:"CA",ccn:"057001",event:"GROUP-1",date:"2024-01-01",reporter:"State Agency",edition});
  const fragment="#hha-regulatory?"+key;
  const d=researchFixture({fail:[true,false],fragment});
  await d.start();
  assert.equal(d.sec().dataset.ready,"error");
  assert.equal(d.renders(),0);
  assert.deepEqual(d.registryCalls,[],"failed shard must not invoke registry navigation");
  await d.retry().handler();
  assert.equal(d.sec().dataset.ready,"true");
  assert.equal(d.renders(),1);
  const rendered=d.sec().children.find(x=>x.type==="rows");
  assert.ok(rendered.exact);
  assert.deepEqual(rendered.ordinals,[2],"authority literal remains part of the group key");
  assert.deepEqual(d.calls,[["manifest",false],["shard","CA",false],["manifest",true],["shard","CA",true]]);
  assert.deepEqual(d.registryCalls,registryNavigation?[{view:"hha-regulatory",state:"CA",ccn:"057001",event:"GROUP-1",date:"2024-01-01",reporter:"State Agency",edition,ordinals:[2],epoch:1,ready:"true",sameManifest:true,aborted:false}]:[],"only the verified exact group reaches the registry helper");
  const dup=researchFixture({fragment:fragment+"&ccn=057002"});
  await dup.start();
  assert.equal(dup.sec().dataset.ready,"invalid");
  assert.deepEqual(dup.calls,[],"ambiguous exact group cannot fall back to a search");
  assert.deepEqual(dup.registryCalls,[],"invalid exact group must not invoke registry navigation");
}
console.log("HHA_PINNED_RETRY_PASS: verified bytes, cache mode, no auto-retry, scoped recovery, persistent failure, stale signal");

