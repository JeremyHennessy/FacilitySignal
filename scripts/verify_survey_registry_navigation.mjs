import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import vm from "node:vm";
const src=readFileSync(new URL("../product/product.js",import.meta.url),"utf8");
const a=src.indexOf("function exactSurveyRegistryOrdinal("),b=src.indexOf("async function appendExactSurveyRegistry(",a);
assert.ok(a>=0&&b>a);
const kit=vm.runInNewContext(src.slice(a,b)+"\n({exactSurveyRegistryOrdinal,verifiedSurveyRegistryItem,surveyRegistryOrigin})",
 {
  URLSearchParams,certificationPin:"good",
  surveyRegistryScopes:{
   "hha-regulatory":{source:"home-health",type:"3",stateIndex:28,ordinalIndex:29,association:"iqies_hha_registry_candidate",
     ref:p=>p.size===3&&p.getAll("state").length===1&&p.getAll("ccn").length===1&&p.getAll("edition").length===1&&p.get("edition")==="E"?Object.fromEntries(p):null}
  }
 });
const scope={source:"home-health",type:"3",stateIndex:28,ordinalIndex:29,association:"iqies_hha_registry_candidate"};
const source={certification_manifest_sha256:"good",certification_period:"2026-07-01/2026-09-30"};
const row=(state,id)=>{const x=Array(30).fill(null);x[28]=state;x[29]=id;return x;};
const r=row(scope.association,40378),item={record:[40378,"MI","3"],directory_candidates:[["home-health","MI","same_state"]]};
assert.equal(kit.exactSurveyRegistryOrdinal(scope,source,[r,r]),40378);
for(const [m,rows] of [[source,[]],[{...source,certification_manifest_sha256:"old"},[r]],[{...source,certification_period:"different"},[r]],[source,[r,row(scope.association,40377)]],[source,[r,row("no_iqies_candidate",40378)]],[source,[row(scope.association,"40378")]]])assert.equal(kit.exactSurveyRegistryOrdinal(scope,m,rows),null);
const k={state:"MI",ccn:"239074"};
assert.ok(kit.verifiedSurveyRegistryItem(scope,k,40378,item));
for (const candidate of [null,{...item,record:[40377,"MI","3"]},{...item,record:[40378,"AK","3"]},{...item,record:[40378,"MI","12"]},{...item,directory_candidates:[]},{...item,directory_candidates:[["hospice","MI","same_state"]]},{...item,directory_candidates:[...item.directory_candidates,...item.directory_candidates]}])
 assert.equal(kit.verifiedSurveyRegistryItem(scope,k,40378,candidate),false);
const target="#hha-regulatory?state=MI&ccn=239074&edition=E";
assert.ok(kit.surveyRegistryOrigin(target,"iqies","239074",item));
for(const value of ["/some-page",target+"&ccn=239074",target.replace("edition=E","edition=old"),target.replace("ccn=239074","ccn=239075"),target.replace("state=MI","state=AK")])
 assert.equal(kit.surveyRegistryOrigin(value,"iqies","239074",item),null);
assert.equal(kit.surveyRegistryOrigin(target,"qies","239074",item),null);
console.log("PASS: exact same-edition source ordinal, single typed state association, and bounded verified native return");
