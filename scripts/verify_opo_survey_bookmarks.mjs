// Exercises the actual browser-local bookmark model from shipped product source.
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';

const sample={state:"HI",ccn:"12P001",event:"233731-H1",date:"2026-07-01",edition:"2e2d82fd5975de1ccd73034ef0a0fa1b3f113ea36c24822dfbf6be62e7ead880"};
const publicFact=[4,sample.ccn,sample.event,sample.date,"E0000","memo","HI","qualified_postal_code",8505];
const regions=["HI","AK","NY","FL"];
const rawSource=readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
function test(s) {
 const one=start=>s.split("\n").find(x=>x.startsWith(start));
 const model=s.slice(s.indexOf("const opoBookmarkStore"),s.indexOf("function opoBookmarkActions"));
 const assess=s.slice(s.indexOf("function opoSurveyRef("),s.indexOf("function opoSurveyRegistryReturn("));
 assert(model.length>0&&assess.length>0);
 const lines=["function need(","function route(","function fiscalDate(","const exactObjectKeys=","const opoPin=","const opoProvider=","const opoSurveyKeys="].map(one);
 assert(lines.every(Boolean));
 const f=new Function(lines.join("\n")+"\n"+assess+"\n"+model+"\nreturn {opoBookmarkStore,opoBookmarkKey,readOpoBookmarks,writeOpoBookmark,removeOpoBookmark,verifiedOpoBookmarkRoute,validOpoBookmark}");
 const m=f();const k=m.opoBookmarkStore;
 const mock=()=>{const map=new Map();return {writes:0,getItem:kk=>map.get(kk)??null,setItem(kk,v){this.writes++;map.set(kk,v);}}};
 const a=mock();
 assert.deepEqual(m.readOpoBookmarks(a,regions),[]);
 assert(m.writeOpoBookmark(a,regions,sample,[publicFact]));
 assert(!m.writeOpoBookmark(a,regions,sample,[publicFact]));
 assert.equal(a.writes,1);
 assert.deepEqual(m.readOpoBookmarks(a,regions),[sample]);
 assert.deepEqual(Object.keys(JSON.parse(a.getItem(k))[0]),["state","ccn","event","date","edition"]);
 const keys=new Set([m.opoBookmarkKey(sample)]);
 const route=m.verifiedOpoBookmarkRoute(sample,regions,keys);
 assert.match(route,/^#opo-regulatory\?/);
 assert.deepEqual(Object.fromEntries(new URLSearchParams(route.split("?")[1])),sample);
 for(const p of [{...sample,state:"AK"},{...sample,date:"2026-07-02"},{...sample,event:"OTHER"},{...sample,edition:"a".repeat(64)},{...sample,date:"2026-02-29"},{...sample,ccn:"12P001 "},{...sample,event:"evil<script>"},{...sample,extra:"private note"}]){
  assert.throws(()=>m.writeOpoBookmark(a,regions,p,[publicFact]));
  assert.equal(m.verifiedOpoBookmarkRoute(p,regions,keys),null);
 }
 assert.equal(m.verifiedOpoBookmarkRoute(sample,regions,new Set()),null);
 assert.throws(()=>m.writeOpoBookmark(a,regions,sample,[[...publicFact.slice(0,7),"uncertain",8505]]));
 assert(!m.removeOpoBookmark(a,regions,{...sample,event:"OTHER"}));
 assert(m.removeOpoBookmark(a,regions,sample));
 assert.equal(a.getItem(k),"[]");
 for(const raw of ['{','true',JSON.stringify([sample,sample]),JSON.stringify([{...sample,date:"2010-02-01"}]),JSON.stringify([{...sample,edition:"x"}]),JSON.stringify([{...sample,notes:"unrequested"}])," ".repeat(14100)]){
  const a=mock(); a.setItem(k,raw);
  assert.throws(()=>m.readOpoBookmarks(a,regions));
  assert.throws(()=>m.writeOpoBookmark(a,regions,sample,[publicFact]));
  assert.throws(()=>m.removeOpoBookmark(a,regions,sample));
  assert.equal(a.getItem(k),raw);assert.equal(a.writes,1);
 }
 const full=mock(),entries=Array.from({length:50},(_,i)=>({...sample,event:"EVENT-"+i}));
 full.setItem(k,JSON.stringify(entries));
 assert.equal(m.readOpoBookmarks(full,regions).length,50);
 assert.throws(()=>m.writeOpoBookmark(full,regions,sample,[publicFact]),/limit reached/);
 assert.deepEqual(m.readOpoBookmarks(full,regions),entries);
 const full2=mock();full2.setItem(k,JSON.stringify([...entries,sample]));
 assert.throws(()=>m.readOpoBookmarks(full2,regions));
 return "PASS: exact pointer, duplicate, source lock, readback, stale and malformed receipt refusal, storage preservation, cap";
}
console.log(test(rawSource));
