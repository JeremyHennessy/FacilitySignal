import test from "node:test";
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {createSnfContractLaborReportCandidate as open} from "../scripts/snf_contract_labor_report_candidate.mjs";
const authority=Object.freeze({mode:"synthetic_fixture_only",public_serving_allowed:false});
const SCOPE="Historical CMS-2540-10 adjusted specified contract personnel expense, USD; not maintenance spending or current purchasing intent";
const r={report_key:"90101",ccn:"001234",state:"AK",period_begin:"2023-10-01",period_end:"2024-09-30"};
const missing={...r,report_key:"90102",period_begin:"2024-01-01",period_end:"2024-12-31"};
const cap={records:[{...r,measures:{}},{...missing,measures:{}}]};
const p={version:1,form:"snf",scope:SCOPE,records:[{...r,contract_labor_usd:12600},{...missing,contract_labor_usd:null}]};
const bytes=x=>Buffer.from(JSON.stringify(x));
const sha=x=>createHash("sha256").update(bytes(x)).digest("hex");
const bind=(pol,p,c,o)=>open(pol,bytes(p),bytes(c),o);
function opts(p1=p,cap1=cap){return {projection_sha256:sha(p1),projection_SHA_actual:sha(p1),capacity_sha256:sha(cap1),capacity_SHA_actual:sha(cap1),report_count:2,positive_count:1,blank_count:1};}
test("withheld paths never touch projection data or make it visible",()=>{
 const explosive=new Proxy({},{get(){throw new Error("unexpected payload access");}});
 for(const policy of [{},undefined,{...authority,public_serving_allowed:true},{...authority,mode:"live"}]){
  assert.deepEqual(open(policy,explosive).lookup(r),{status:"withheld_pending_public_admission",evidence:null,csv:null});
 }
});
test("joined historical report carries exact key, USD, caveat and CSV order",()=>{
 const x=bind(authority,p,cap,opts()).lookup(r);
 assert.equal(x.status,"reported_positive");assert.equal(x.evidence.amount_usd,12600);
 assert.deepEqual(x.evidence.fiscal_period,[r.period_begin,r.period_end]);assert.equal(x.evidence.unit,"USD");
 assert.deepEqual(x.csv[1],[...Object.values(r),12600,"reported_positive","USD",sha(p)]);
 assert.match(x.evidence.limitation,/not current spending/);
});
test("empty source amount remains null in report and export",()=>{
 const x=bind(authority,p,cap,opts()).lookup(missing);
 assert.equal(x.status,"not_reported");assert.equal(x.evidence.amount_usd,null);
 assert.equal(x.csv[1][5],null);assert.match(x.evidence.limitation,/does not mean zero/);
});
test("no report fallback across period, CCN, state or same site's other report",()=>{
 const i=bind(authority,p,cap,opts());
 for(const q of [{...r,ccn:"001235"},{...r,state:"IL"},{...r,period_end:"2024-09-29"},{...r,report_key:"90102"}]){
  assert.deepEqual(i.lookup(q),{status:"no_exact_historical_report",evidence:null,csv:null});
 }
 assert.equal(i.lookup({...r,period_end:"2024-02-30"}).status,"invalid_report_identity");
 assert.equal(i.lookup({...r,ccn:1234}).status,"invalid_report_identity");
});
test("shape, duplicate, numeric states and independent pin mismatch fail closed",()=>{
 const change=(fields)=>({...p,records:[{...p.records[0],...fields},p.records[1]]});
 for(const [candidate,reason] of [[change({inferred_supplier:"synthetic"}),/fields/],[change({ccn:"001235"}),/mismatch/],
  [change({report_key:"90102"}),/mismatch|repeated/],[change({contract_labor_usd:0}),/monetary/],
  [change({contract_labor_usd:"12600"}),/monetary/],[change({contract_labor_usd:1.5}),/monetary/],[change({contract_labor_usd:null}),/counts/]]){
  assert.throws(()=>bind(authority,candidate,cap,opts(candidate)),reason);
 }
 assert.throws(()=>bind(authority,p,cap,{...opts(),projection_sha256:"0".repeat(64)}),/not verified/);
 const bad={records:[cap.records[0],cap.records[0]]};assert.throws(()=>bind(authority,p,bad,opts(p,bad)),/repeated capacity/);
});
test("verified source provenance is immutable after binding",()=>{
 const options=opts(),expected=options.projection_sha256;
 const bound=bind(authority,p,cap,options);
 options.projection_sha256="0".repeat(64);
 for(const query of [r,missing]){
  const result=bound.lookup(query);
  assert.equal(result.evidence.projection_sha256,expected);
  assert.equal(result.csv[1].at(-1),expected);
 }
});
