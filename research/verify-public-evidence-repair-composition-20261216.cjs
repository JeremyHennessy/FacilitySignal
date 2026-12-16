const fs=require('node:fs'); const crypt=require('node:crypto');const modulePath=process.argv[2]; if(!modulePath)throw Error('Usage: node fixture.cjs PATH_TO_COMPOSITION_PRODUCT_JS');const bytes=fs.readFileSync(modulePath);if(crypt.createHash('sha256').update(bytes).digest('hex')!=='ea7e77a51f96778d486b929c17f0b0141130dae6259b04eaa3a11217d048a7ab')throw Error('Wrong composition bytes');const exactSource=bytes.toString('utf8').split('\n').find(line=>line.startsWith('async function exact('));if(!exactSource)throw Error('Missing exact()');

const assert=require('node:assert/strict');
const crypto=require('node:crypto').webcrypto;
const ROOT='/FacilitySignal/web/'; const cache=new Map();
const need=(ok,reason)=>{if(!ok)throw Error(reason)};
let calls,steps;
const good=Buffer.from('{"rows":[119]}'),bad=Buffer.from('{"rows":[0]}');
function resp(status,body=good){return {status,ok:status>=200&&status<300,arrayBuffer:async()=>body.buffer.slice(body.byteOffset,body.byteOffset+body.byteLength)};}
const fetch=async(url,opts)=>{calls.push([url,opts.cache??'default']);const x=steps.shift();if(typeof x==='function')return x();assert.ok(x,'unexpected request');return x;};
const exact=new Function('need','cache','ROOT','fetch','crypto','return ('+exactSource+')')(need,cache,ROOT,fetch,crypto);
(async()=>{
const pin=Buffer.from(await crypto.subtle.digest('SHA-256',good)).toString('hex');
const state='cms-hospital-general/shards/MO.json',neighbor=state.replace('MO','MI'),exactq='cms-qcor-hospital/shards/NC-3.json',older='cms-qcor-extension/shards/FS-032-03.json';
const url=(p)=>ROOT+p+'?v='+pin.slice(0,16);
const use=(p,options={})=>exact(p,options.hash??pin,options.signal??new AbortController().signal,2e7,options.reload);
const reset=(...r)=>{cache.clear();calls=[];steps=r};
reset(resp(503),resp(200));assert.deepEqual(await use(state),{rows:[119]});assert.deepEqual(calls,[[url(state),'default'],[url(state),'reload']]);await use(state);assert.equal(calls.length,2);
for(const p of [neighbor,exactq]){reset(resp(503),resp(200));await assert.rejects(use(p),e=>e.status===503&&e.sourcePath===p);assert.deepEqual(calls,[[url(p),'default']]);}
reset(resp(503),resp(200));await assert.rejects(use(exactq),e=>e.status===503);assert.deepEqual(await use(exactq,{reload:true}),{rows:[119]});assert.deepEqual(calls,[[url(exactq),'default'],[url(exactq),'reload']]);
reset(resp(503),resp(503),resp(200));await assert.rejects(use(state),e=>e.status===503&&e.sourcePath===state);assert.equal(calls.length,2);
for(const status of [403,404]){reset(resp(status),resp(200));await assert.rejects(use(state),e=>e.status===status);assert.equal(calls.length,1);}
reset(resp(200,bad),resp(200));await assert.rejects(use(state),/Source edition changed/);assert.equal(calls.length,1);assert.equal(cache.size,0);
reset(resp(200));await assert.rejects(use(state,{hash:'x'}),/Unpinned source/);assert.equal(calls.length,0);
const ac=new AbortController();reset(resp(503),resp(200));const abort=use(state,{signal:ac.signal});setTimeout(()=>ac.abort(),25);await assert.rejects(abort,e=>e.name==='AbortError');assert.equal(calls.length,1);
reset(resp(503),resp(200));await use(older);assert.deepEqual(calls,[[url(older),'default'],[url(older),'reload']]);
console.log('PASS 10 narrow request, stop and provenance cases');
})().catch(e=>{console.error(e);process.exit(1)});
