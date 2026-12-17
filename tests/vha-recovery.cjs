const assert=require("node:assert/strict"),{test}=require("node:test"),crypto=require("node:crypto");
const code=require("node:fs").readFileSync("product/product.js","utf8").split("\n").find(x=>x.startsWith("async function exact("));
const hash=crypto.createHash('sha256').update('{}').digest('hex');
for(const [state,statuses,body,expected] of [["OR",[503,200],"{}",true],["KS",[503,200],"{}",true],["OR",[503,503],"{}",false],["KS",[503,200],"[]",false],["KS",[404],"{}",false],["ZZ",[503],"{}",false]]){
 test(state+" "+statuses+" "+body,async()=>{
  const calls=[];
  const load=Function("fetch","ROOT","need","cache","crypto",code+";return exact")(async(u,o)=>{calls.push([u,o]);return new Response(body,{status:statuses[calls.length-1]||500})},"/",assert.ok,new Map(),crypto.webcrypto);
  const p=load("cms-hospital-remaining-vha/shards/remaining-vha-behavioral-vha-unlinked-"+state+".json",hash,new AbortController().signal);
  if(expected)assert.deepEqual(await p,{});
  else await assert.rejects(p,body==="[]" ? /edition changed/ : /Source unavailable/);
  assert.equal(calls.length,statuses.length);
  if(calls.length===2){assert.equal(calls[0][0],calls[1][0]);assert.equal(calls[1][1].redirect,"error");assert.equal(calls[1][1].cache,"reload")}
 });
}
