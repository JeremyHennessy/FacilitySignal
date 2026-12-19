import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";
const source=readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
function pick(start){
 const i=source.indexOf(start); assert.ok(i>=0,start);
 const e=source.indexOf("\n}",i);
 assert.ok(e>=0);
 return source.slice(i,e+2);
}
const route=source.split("\n").find(s=>s.startsWith("function route("));
const key=source.split("\n").find(s=>s.startsWith("const certificationKey="));
const ctx={location:{href:"https://example.org/FacilitySignal/product/?utm_source=review&campaign=keep-out#facility?return=private-context"},URL,URLSearchParams};
vm.runInNewContext([route,key,pick("function registryPortableUrl("),pick("function registryPortableRequest(")].join("\n"),ctx);
let count=0;
for(const [i,registry,fixture] of [[1,"qies","12P001"],[2,"iqies","012306"],[3,"clia","01D1234567"]]){
 const sha=String(i).repeat(64), item={record:[2777]}, pin={source_sha256:sha,source_rows:10000}, manifest={sources:{[registry]:pin}};
 const out=new URL(ctx.registryPortableUrl(registry,fixture,pin,item));
 assert.equal(out.pathname,"/FacilitySignal/product/");assert.equal(out.search,"");
 assert.equal(out.hash.slice(0,24),"#certification-registry?");
 const q=new URLSearchParams(out.hash.split("?")[1]), token=sha+".2777";
 assert.deepEqual([...q],[["registry",registry],["key",fixture],["record",token]]);
 const req=ctx.registryPortableRequest(q,registry,fixture,manifest);
 assert.equal(req.ordinal,2777);assert.equal(req.edition,sha);count+=6;
 const legacy=new URLSearchParams("registry="+registry+"&key="+fixture+"&ordinal=2777");
 assert.equal(ctx.registryPortableRequest(legacy,registry,fixture,manifest),null);count++;
 for(const change of [
    q=>q.append("record",token),q=>q.append("key",fixture),q=>q.append("registry",registry),
    q=>q.set("record","a".repeat(64)+".2777"),q=>q.set("record",sha+".0"),
    q=>q.set("record",sha+".02777"),q=>q.set("record",sha+".10001"),
    q=>q.set("record",sha+".2777.1"),q=>q.append("return","#home"),q=>q.set("record",""),
    q=>q.set("registry","not-"+registry),q=>q.set("key","ZZ0000"),q=>q.delete("key")
 ]){
  const bad=new URLSearchParams(q);change(bad);
  assert.equal(ctx.registryPortableRequest(bad,registry,fixture,manifest),false);count++;
 }
}
assert.ok(source.includes("if(portable&&(!item||source.source_sha256!==portable.edition||item.record[0]!==portable.ordinal)){invalidExact(sec);return}"));
assert.ok(source.includes('...certificationFields,"exact_registry_url"'));
console.log("EXACT_PORTABLE_REGISTRY_PASS",count+2);
