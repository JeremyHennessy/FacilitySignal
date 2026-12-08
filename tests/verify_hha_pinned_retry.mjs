import assert from "node:assert/strict";
import {createHash,webcrypto} from "node:crypto";
import {readFileSync} from "node:fs";
import {createContext,runInContext} from "node:vm";

const js=readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const exactStart=js.indexOf("async function exact("), exactEnd=js.indexOf("\n",exactStart);
const bodyStart=js.indexOf("function hhaSurveyUnavailable("), bodyEnd=js.indexOf("\nasync function appendHhaSurvey",bodyStart);
assert.ok(exactStart>=0&&exactEnd>exactStart&&bodyStart>=0&&bodyEnd>bodyStart);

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

function researchFixture({fail=[false],navigateAway=false}={}) {
  const app={children:[],append(...els){this.children.push(...els);}};
  let renders=0;
  const calls=[];
  const mk=(type,cls,t)=>({type,t,cls,dataset:{},isConnected:true,children:[],
    append(...els){this.children.push(...els);},replaceChildren(...els){this.children=els;},remove(){}});
  const manifest={source:{report_period:"period",certification_period:"period",report_url:"/source"},summary:{source_observations:1,field_presence:{qualified_ccn_literal:{null:0}}},shards:{CA:{rows:1}}};
  const row=Array(30).fill(null);row[0]=2;row[1]="CA";row[4]="057001";row[9]="2024-01-01";row[24]="nonmemo_tag";row[25]="state";row[27]=true;
  const h=createContext({app,serial:1,Object,hhaSurveyTitle:"Evidence",
    pagehead:(..._)=>mk("pagehead"),panel:(...els)=>{const a=mk("panel");a.append(...els);return a;},
    node:mk,link:(..._)=>mk("link"),route:()=>"/",n:String,facts:()=>mk("facts"),hhaSurveyLimit:()=>mk("limit"),hhaSurveyControls:()=>mk("controls"),
    hhaSurveyKinds:{nonmemo_tag:"Tag"},hhaSurveyAuthorities:{state:"State"},
    need:(v,msg)=>{if(!v)throw Error(msg);},provenance:()=>mk("provenance"),button:(t,handler)=>({...mk("button",null,t),handler}),
    hhaSurveyManifest:async(s,reload)=>{calls.push(["manifest",reload]);return manifest;},
    hhaSurveyRows:async(m,st,s,reload)=>{calls.push(["rows",st,reload]);if(fail.shift()!==false)throw Error("unavailable");return [row];},
    renderHhaSurveyRows:(sec,m,rows)=>{renders++;sec.append({...mk("rows"),count:rows.length});},
  });
  runInContext(js.slice(bodyStart,bodyEnd),h);
  const controller=new AbortController();
  const start=()=>h.hhaSurveyResearch({state:"CA",q:"057001"},controller.signal,1);
  const sec=()=>app.children.find(c=>c.id==="hha-regulatory-history");
  const retry=()=>sec().children.find(c=>c.type==="button"&&c.t==="Retry home health verification");
  return {app,calls,controller,start,sec,retry,renders:()=>renders};
}
const a=researchFixture({fail:[true,false]});
await a.start();
assert.equal(a.sec().dataset.ready,"error");assert.equal(a.renders(),0);assert.equal(a.sec().dataset.jurisdiction,"CA");
await a.retry().handler();
assert.equal(a.sec().dataset.ready,"true");assert.equal(a.renders(),1);assert.equal(a.app.children.length,3);
assert.equal(a.sec().children.find(x=>x.type==="rows").count,1);assert.equal(a.retry(),undefined);
assert.deepEqual(a.calls,[["manifest",false],["rows","CA",false],["manifest",true],["rows","CA",true]]);
const b=researchFixture({fail:[true,true]});
await b.start();await b.retry().handler();
assert.equal(b.renders(),0);assert.equal(b.sec().dataset.ready,"error");
assert.ok(b.retry(),"continued mismatched/failed bytes stay unavailable; retry is explicit");
const c=researchFixture({fail:[true,false]});
await c.start(); const old=c.retry();c.controller.abort();await old.handler();
assert.equal(c.renders(),0);assert.equal(c.calls.length,2,"obsolete route does not trigger a new request");
console.log("HHA_PINNED_RETRY_PASS: verified bytes, cache mode, no auto-retry, scoped recovery, persistent failure, stale signal");
