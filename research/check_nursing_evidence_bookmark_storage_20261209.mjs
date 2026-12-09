import fs from "node:fs";
import assert from "node:assert/strict";
import vm from "node:vm";

const js=fs.readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const start=js.indexOf("const nursingEvidenceStoreKey=");
const end=js.indexOf("function nursingEvidenceSaveActions(",start);
assert(start>=0&&end>start);
const route=js.slice(js.indexOf("function route("),js.indexOf("function parse("));
const api=vm.runInNewContext(route+js.slice(start,end)+
 "\n({key:nursingEvidenceStoreKey,validNursingEvidenceBookmark,readNursingEvidenceBookmarks,writeNursingEvidenceBookmark,removeNursingEvidenceBookmark,nursingEvidenceBookmarkLink})",
 {URLSearchParams,need:(x,msg)=>{if(!x)throw Error(msg)}});
let store=new Map(), writes=0,savedFacilities='facilitysignal.public.portfolio.v1';
const storage={getItem:k=>store.has(k)?store.get(k):null,setItem:(k,v)=>{store.set(k,v);writes++}};
const states=["NY","AZ"],pack="509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948";
const selected={state:"NY",ccn:"335148",tag:"K0281",edition:"2026-10-28",family:"fire_citations",pack,position:1,compare_position:0};
const pair={...selected,compare_position:17};
assert(api.validNursingEvidenceBookmark(selected,states));
assert(api.validNursingEvidenceBookmark(pair,states));
store.set(savedFacilities,"untouched-fixture");
assert(api.writeNursingEvidenceBookmark(storage,states,selected));
assert(api.writeNursingEvidenceBookmark(storage,states,pair));
assert(!api.writeNursingEvidenceBookmark(storage,states,pair));
assert.equal(writes,2);
assert.equal(store.get(savedFacilities),"untouched-fixture");
assert.equal(JSON.stringify(api.readNursingEvidenceBookmarks(storage,states)),JSON.stringify([selected,pair]));
const p=new URLSearchParams(api.nursingEvidenceBookmarkLink(pair,pair.edition,pair.pack).split("?")[1]);
assert.equal(p.get("saved_tag"),"K0281");assert.equal(p.get("compare_position"),"17");assert.equal(p.get("pack"),pack);
assert.equal(api.nursingEvidenceBookmarkLink(pair,"2025-10-28",pack),null);
assert.equal(api.nursingEvidenceBookmarkLink(pair,pair.edition,"0".repeat(64)),null);
assert(!api.nursingEvidenceBookmarkLink(selected,selected.edition,pack).includes("compare_position"));
api.removeNursingEvidenceBookmark(storage,states,selected);
assert.equal(JSON.stringify(api.readNursingEvidenceBookmarks(storage,states)),JSON.stringify([pair]));
api.removeNursingEvidenceBookmark(storage,states,selected);assert.equal(writes,3);
const bad=[null,false,"bad",[],{...selected,ccn:"335148?query"},{...selected,ccn:335148},
 {...selected,compare_position:1},{...selected,compare_position:-1},{...selected,position:0},{...selected,position:"1"},
 {...selected,position:100000000},{...selected,compare_position:100000000},{...selected,compare_position:.1},
 {...selected,edition:"x"},{...selected,pack:"z".repeat(64)},{...selected,tag:"K0281<script>"},
 {...selected,tag:"javascript:"},{...selected,family:"penalties"},{...selected,state:"ZZ"},
 {...selected,private_note:"private notes must not be accepted"},{...selected,__bad:"false"}];
for(const row of bad){
 assert(!api.validNursingEvidenceBookmark(row,states));const before=writes;
 assert.throws(()=>api.writeNursingEvidenceBookmark(storage,states,row),/Invalid nursing evidence/);
 assert.equal(writes,before);
}
for(const malformed of ["{broken","null","{}",JSON.stringify([pair,pair]),JSON.stringify([bad[4]]),"x".repeat(24001)]){
 store.set(api.key,malformed);const before=writes;
 assert.throws(()=>api.readNursingEvidenceBookmarks(storage,states),/storage unchanged/);
 assert.throws(()=>api.writeNursingEvidenceBookmark(storage,states,selected),/storage unchanged/);
 assert.throws(()=>api.removeNursingEvidenceBookmark(storage,states,pair),/storage unchanged/);
 assert.equal(writes,before);assert.equal(store.get(api.key),malformed);
}
store.delete(api.key);
for(let i=1;i<=60;i++)assert(api.writeNursingEvidenceBookmark(storage,states,{...selected,position:i}));
assert.throws(()=>api.writeNursingEvidenceBookmark(storage,states,{...selected,position:61}),/limit reached/);
assert.equal(api.readNursingEvidenceBookmarks(storage,states).length,60);
assert.equal(store.get(savedFacilities),"untouched-fixture");
console.log(JSON.stringify({status:"PASS",invalidPointerCases:bad.length,corruptCollections:6,bounded:60,wholeSourceRowsSaved:false,legacyKeyUntouched:true}));

