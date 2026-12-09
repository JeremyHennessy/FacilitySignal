import assert from "node:assert/strict";
import fs from "node:fs";
const product=fs.readFileSync(process.argv[2]||"product/product.js","utf8"), slice=(a,b)=>{
 const i=product.indexOf(a),j=product.indexOf(b,i+1);assert.ok(i>=0&&j>i,[a,b]);return product.slice(i,j);
};
const need=(v,msg)=>{if(!v)throw Error(msg)},key=r=>[r.source,r.state,r.ccn].join(":");
const fiscalDate=x=>typeof x==="string"&&/^\d{4}-\d\d-\d\d$/.test(x)&&!isNaN(Date.parse(x))&&new Date(x).toISOString().slice(0,10)===x;
const sourcePins={nursing:["Nursing homes","2026-10-28"]};
const nursingRegulatoryPin="d".repeat(64);
const families=["survey_dates","health_citations","fire_citations","survey_summary","penalties"];
const nursingRegulatorySources=Object.fromEntries(families.map(f=>[f,[f+"-dataset","a".repeat(64),"exact_ccn_state",0,["survey_date","health_survey_date","fire_survey_date","penalty_date","reported_correction_date","reported_payment_denial_start"]]]));
const nursingRegulatoryBucket=(ccn,state)=>state+"-"+[...ccn].reduce((a,c)=>a+c.charCodeAt(0),0)%8;
const verified=new Map(),hits=[];
let loader=(r,s)=>{s.throwIfAborted();const b=nursingRegulatoryBucket(r.ccn,r.state);hits.push(b);const m=verified.get(b);if(!m)throw Error("offline");return {verifiedBucketRecords:m}};
const api=new Function("need","key","fiscalDate","sourcePins","nursingRegulatorySources","nursingRegulatoryPin","nursingRegulatoryBucket","loadNursingRegulatory",
 slice("const nursingDateAxes=","function nursingDateContext(")+
 slice("const nursingChronologyAxes=","function nursingChronologySelection(")+
 slice("function organizationDateCounts(","function organizationDateExport(")+
 slice("function savedComparisonDatesScope(","async function appendSavedComparisonDateCoverage(")+
 "return {nursingChronologyAxes,savedComparisonDatesScope,savedComparisonDateExport,loadSavedComparisonDates};"
)(need,key,fiscalDate,sourcePins,nursingRegulatorySources,nursingRegulatoryPin,nursingRegulatoryBucket,(...a)=>loader(...a));
assert.equal(api.nursingChronologyAxes.length,9);
const d=(source,state,ccn,kind="Exact source record",release=source==="nursing"?"2026-10-28":"2026-10-31")=>{
 const saved={source,state,ccn,name:"Provider "+ccn,release};
 return {saved,record:kind==="Exact source record"?saved:null,resolution:kind};
};
const a=d("nursing","AZ","030011"),b=d("nursing","NY","030011"),c=d("nursing","AZ","030020"),h=d("hospital","AZ","030011"),missing=d("nursing","NM","030004","No matching record"),unavailable=d("nursing","NV","030004","Source unavailable");
assert.equal(nursingRegulatoryBucket(a.saved.ccn,"AZ"),nursingRegulatoryBucket(c.saved.ccn,"AZ"));
const rowsByOrigin=(ds)=>Object.fromEntries(families.map(f=>[f,ds.map(x=>Array(6).fill(x))]));
const R1=["2026-05-22",null,"2026-02-30","2026-05-23","2026-05-22"],R2=["2025-12-04"];
const az=nursingRegulatoryBucket(a.saved.ccn,"AZ");
verified.set(az,{[a.saved.ccn]:rowsByOrigin(R1),[c.saved.ccn]:rowsByOrigin([])});
verified.set(nursingRegulatoryBucket(b.saved.ccn,"NY"),{[b.saved.ccn]:rowsByOrigin(R2)});
let checks=0;
const signal=new AbortController().signal;
for(const [source,field] of api.nursingChronologyAxes){
 const cd_axis=source+":"+field;
 for(const [extra,m] of [[{},3],[{cd_from:"2026-05-22",cd_to:"2026-05-22"},2],[{cd_mode:"undated"},2],[{cd_from:"2027-01-01"},0]]){
  const s=api.savedComparisonDatesScope({cd_axis,...extra});assert.ok(s);hits.length=0;
  const list=await api.loadSavedComparisonDates([a,b,c,h],s,signal);
  assert.deepEqual(list.map(x=>x.status),["verified_rows","verified_rows","verified_empty_family","not_applicable"]);
  assert.deepEqual(list[0].date,{matching:m,missing:2,retained:5});
  assert.equal(list[1].date.retained,1);assert.equal(list[2].date.matching,0);assert.equal(list[3].date,null);
  assert.equal(hits.length,2);assert.equal(new Set(hits).size,2);
  const [header,...exports]=api.savedComparisonDateExport(list,s);assert.ok(exports.every(r=>r.length===header.length));
  assert.equal(exports[0][header.indexOf("qualified_date_field")],field);assert.equal(exports[0][header.indexOf("matching_date_references")],m);
  assert.equal(exports[2][header.indexOf("retained_family_rows")],0);assert.equal(exports[3][header.indexOf("retained_family_rows")],"");
  assert.equal(exports[3][header.indexOf("qualified_source_sha256")],"");checks+=12;
 }
}
const scope=api.savedComparisonDatesScope({cd_axis:"fire_citations:survey_date"});const f=d("nursing","AZ","030101");
const rr=await api.loadSavedComparisonDates([f,missing,unavailable,h],scope,signal);
assert.deepEqual(rr.map(x=>x.status),["regulatory_unavailable","no_directory_match","directory_unavailable","not_applicable"]); assert.ok(rr.every(x=>x.date===null));
const corrupted=[...verified];verified.get(az)[c.saved.ccn].fire_citations=[["short invalid row"]];
const bad=await api.loadSavedComparisonDates([a,b,c],scope,signal);
assert.deepEqual(bad.map(x=>x.status),["regulatory_unavailable","verified_rows","regulatory_unavailable"]);
await assert.rejects(api.loadSavedComparisonDates([a,a],scope,signal),/scope/);
await assert.rejects(api.loadSavedComparisonDates([a,{...b,record:a.record}],scope,signal),/association/);
const ctl=new AbortController();loader=()=>{ctl.abort();throw Error("obsolete")};
await assert.rejects(api.loadSavedComparisonDates([a,b],scope,ctl.signal),{name:"AbortError"});
for(const args of [{cd_axis:"fabricated"},{cd_axis:"fire_citations:survey_date",cd_from:"2026-02-30"},{cd_mode:"undated",cd_to:"2026-05-22"},{cd_from:"2026-03-01",cd_to:"2026-02-01"},{cd_mode:"recent"}])assert.equal(api.savedComparisonDatesScope(args),null);
console.log(JSON.stringify({status:"PASS",chronology_protocol_assertions:checks+11,axes:9,unresolved_distinctions:4,partial_bucket_rejection:true,cancelled_result_rejected:true}));
