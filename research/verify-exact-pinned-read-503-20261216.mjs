// Exercise the actual browser loader with an offline fetch fixture; no public calls.
import assert from "node:assert/strict";
import {createHash, webcrypto} from "node:crypto";
import {readFileSync} from "node:fs";
import vm from "node:vm";

const text = readFileSync(new URL("../product/product.js", import.meta.url), "utf8");
const loader = text.match(/^async function exact\([^\n]+$/m)?.[0];
assert.ok(loader, "actual product loader must be present");
const source = '{"edition":"exact","rows":[1]}';
const pin = createHash("sha256").update(source).digest("hex");
const paths = [
  "cms-hospital-catalog/shards/catalog-ipf-facility-matched-OH.json",
  "dialysis-service-evidence.json",
  "cms-held-factual-asc/shards/catalog-asc-quality-facility-unmatched-MD.json",
];
const ROOT = "https://test.invalid/web/";
const need = (predicate, message) => { if (!predicate) throw new Error(message); };
const response = (status, body=source, redirected=false) => ({
  status, redirected, ok: status>=200 && status<300,
  arrayBuffer: async () => new TextEncoder().encode(body),
});
function fixture(queue, pending) {
  const calls = [], cache = new Map();
  const exact = vm.runInNewContext(loader+";exact", {
    ROOT, cache, need, TextDecoder, crypto: webcrypto,
    setTimeout: (cb, delay) => { assert.equal(delay, 250); if(pending)pending();cb(); },
    fetch: async (url, options) => {
      calls.push({url, ...options});
      assert.ok(queue.length, "unexpected request");
      const next = queue.shift();
      if (next instanceof Error) throw next;
      return next;
    },
  });
  return {exact, calls, cache};
}
let scenarios=0;
for (const path of paths) {
  const good = fixture([response(503),response(200)]);
  const sig=new AbortController().signal;
  assert.equal((await good.exact(path,pin,sig)).edition, "exact");
  assert.equal(good.calls.length,2);
  assert.equal(good.calls[0].url,ROOT+path+"?v="+pin.slice(0,16));
  assert.equal(good.calls[1].url,good.calls[0].url);
  assert.equal(good.calls[1].signal,sig);
  assert.ok(good.calls.every(c=>c.redirect==="error"));
  assert.equal(good.calls[1].cache,"reload");
  await good.exact(path,pin,sig);
  assert.equal(good.calls.length,2);
  scenarios++;
  for(const [queue,pattern,requests,max] of [
    [[response(503),response(503)],/Source unavailable/,2],
    [[response(503),response(200,"bad")],/edition changed/,2],
    [[response(503),response(200)],/Source too large/,2,3],
    [[response(503,true,true)],/Source unavailable/,1],
    [[response(200,"bad")],/edition changed/,1],
    [[response(403)],/Source unavailable/,1],
    [[response(429)],/Source unavailable/,1],
    [[response(404)],/Source unavailable/,1],
    [[response(502)],/Source unavailable/,1],
    [[new TypeError("Redirect refused")],/Redirect refused/,1],
  ]){
    const f=fixture(queue);
    await assert.rejects(f.exact(path,pin,sig,max),pattern);
    assert.equal(f.calls.length,requests);
    assert.equal(f.cache.size,0);
    scenarios++;
  }
  const c=new AbortController(), abort=fixture([response(503)],()=>c.abort());
  await assert.rejects(abort.exact(path,pin,c.signal),{name:"AbortError"});
  assert.equal(abort.calls.length,1);
  assert.equal(abort.cache.size,0);
  scenarios++;
}
for(const path of ["cms-hospital-catalog/shards/catalog-ipf-facility-matched-PA.json","other.json","dialysis-service-evidence.json.bak","cms-held-factual-asc/shards/catalog-asc-quality-facility-unmatched-VA.json"]){
 const f=fixture([response(503)]);
 await assert.rejects(f.exact(path,pin,new AbortController().signal),/Source unavailable/);
 assert.equal(f.calls.length,1);
 assert.equal(f.calls[0].redirect,undefined);
 scenarios++;
}
const legacy=fixture([response(503),response(200)]);
await legacy.exact("cms-hospital-general/shards/MO.json",pin,new AbortController().signal);
assert.equal(legacy.calls.length,2);
assert.equal(legacy.calls[0].redirect,undefined);
scenarios++;
console.log("Exact source loader: "+scenarios+" offline scenarios passed");
