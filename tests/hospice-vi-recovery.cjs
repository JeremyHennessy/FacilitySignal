const test = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {createHash} = require('node:crypto');
const source = readFileSync(__dirname+'/../product/product.js','utf8');
const exactLine = source.split('\n').find(line=>line.startsWith('async function exact('));
const path = 'cms-qcor-hospice/shards/VI.json';
const hash = createHash('sha256').update('{}').digest('hex');
async function replay(statuses, options={}){
  const calls=[], controller=new AbortController();
  const fetch=async (url,init)=>{
    calls.push([url,init.cache,init.redirect]);
    if(options.cancel)controller.abort();
    return {status:statuses.shift(),get ok(){return this.status===200},redirected:!!options.redirected,
      arrayBuffer:async()=>new TextEncoder().encode(options.corrupt?'[]':'{}').buffer};
  };
  const exact=Function('fetch','cache','ROOT','need','crypto',exactLine+'\nreturn exact')(
    fetch,new Map(),'../web/',assert.ok,require('node:crypto').webcrypto);
  const result=exact(options.path||path,hash,controller.signal);
  if(options.error)await assert.rejects(result,options.error);
  else assert.deepEqual(await result,{});
  return calls;
}
test('VI retries a single nonredirected 503 with identical pin and fresh cache',async()=>{
  const url='../web/'+path+'?v='+hash.slice(0,16);
  const calls=[[url,undefined,'error'],[url,'reload','error']];
  assert.deepEqual(await replay([503,200]),calls);
  assert.deepEqual(await replay([503,503],{error:/unavailable/}),calls);
  assert.deepEqual(await replay([503,200],{corrupt:true,error:/edition changed/}),calls);
});
test('denial, redirect, other shards, changed bytes and cancellation remain terminal',async()=>{
  for(const [status,opts] of [[403,{}],[503,{redirected:true}],[503,{path:path.replace('VI','AL')}],[200,{corrupt:true}],[503,{cancel:true}]])
    assert.equal((await replay([status],{...opts,error:/unavailable|edition changed|aborted/i})).length,1);
});
