// Exercise the exact product loader against sealed regulatory response bytes. No public traffic.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {createHash,webcrypto} from 'node:crypto';
import vm from 'node:vm';
const [product,tree]=process.argv.slice(2);
const source=readFileSync(join(product,'product/product.js'),'utf8');
const code=source.split('\n').find(l=>l.startsWith('async function exact('));
assert.ok(code);
const paths=[
 'cms-hospital-remaining-vha/shards/remaining-vha-timely-vha-unlinked-OK.json',
 'cms-hospital-remaining-structured/shards/remaining-psi-precision-matched-VT.json',
 'cms-qcor-extension/shards/FS-032-25.json',
 'cms-hospital-remaining-structured/shards/remaining-spending-claim-matched-VA.json'
];
for(const path of paths){
 const payload=readFileSync(join(tree,'web',path)),pin=createHash('sha256').update(payload).digest('hex');
 const root='https://jeremyhennessy.github.io/FacilitySignal/web/';
 for(const [test,expected] of [['success',2],['persistent',2],['invalid',2],['missing',1],['unrelated',1],['cancel',1]]){
  const controller=new AbortController(),calls=[],cache=new Map();
  const p=test==='unrelated'?'outside/'+path:path;
  const ctx=vm.createContext({ROOT:root,cache,TextDecoder,crypto:webcrypto,need:(ok,msg)=>assert.ok(ok,msg),
   setTimeout:(cb,ms)=>{assert.equal(ms,250);if(test==='cancel')controller.abort();cb()},
   fetch:async(url,opts)=>{
    calls.push([url,opts.cache]);
    assert.equal(opts.signal,controller.signal);
    if(test==='missing')return new Response(null,{status:404});
    if(calls.length===1||test==='persistent')return new Response(null,{status:503});
    return new Response(test==='invalid'?'{}':payload);
   }});
  vm.runInContext(code,ctx);
  const run=()=>ctx.exact(p,pin,controller.signal);
  if(test==='success'){
   const doc=await run();
   assert.equal(JSON.stringify(doc),JSON.stringify(JSON.parse(payload)));
   assert.equal(await run(),doc);
  }else{
   await assert.rejects(run,test==='cancel'?{name:'AbortError'}:test==='invalid'?/Source edition changed/:/Source unavailable/);
   assert.equal(cache.size,0);
  }
  assert.equal(calls.length,expected);
  for(const [i,[url,mode]] of calls.entries()){
   assert.equal(url,root+p+'?v='+pin.slice(0,16));assert.equal(mode,i?'reload':undefined);
  }
 }
 console.log('PASS',path,pin);
}
