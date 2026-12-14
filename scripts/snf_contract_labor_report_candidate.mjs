// Offline app-adapter candidate only. This module does not fetch, enable a route or publish any amount.
import {createHash} from "node:crypto";
const SCOPE = "Historical CMS-2540-10 adjusted specified contract personnel expense, USD; not maintenance spending or current purchasing intent";
const KEY = ["report_key","ccn","state","period_begin","period_end"];
const FIELD = "contract_labor_usd";
const HEADERS = [...KEY, FIELD, "evidence_status", "unit", "projection_sha256"];
const sha = (v) => typeof v === "string" && /^[0-9a-f]{64}$/.test(v);
const ccn = (v) => typeof v === "string" && /^[0-9A-Z]{6}$/.test(v);
const state = (v) => typeof v === "string" && /^[A-Z]{2}$/.test(v);
const report = (v) => typeof v === "string" && /^\d{1,20}$/.test(v);
const date = (v) => typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v) &&
  Number.isFinite(Date.parse(v+"T00:00:00Z")) && new Date(v+"T00:00:00Z").toISOString().slice(0,10) === v;
const exact = (x, keys) => !!x && typeof x === "object" && !Array.isArray(x) &&
  Object.keys(x).length === keys.length && keys.every(k=>Object.hasOwn(x,k));
function need(ok,reason) { if(!ok) throw new Error(reason); }
function identity(x) {
  return report(x?.report_key) && ccn(x.ccn) && state(x.state) &&
    date(x.period_begin) && date(x.period_end) && x.period_end >= x.period_begin;
}
function lookupTuple(x){ return KEY.map(k=>x[k]); }
const noMeasure = (status) => ({status,evidence:null,csv:null});
const protectedState = Object.freeze({
  status:"withheld_pending_public_admission",
  lookup:()=>noMeasure("withheld_pending_public_admission"),
});
function resolveBound(projectionBytes, capacityBytes, opts) {
  const digest=(b)=>createHash("sha256").update(b).digest("hex");
  const projectionSha256 = opts.projection_sha256;
  need(projectionBytes instanceof Uint8Array && capacityBytes instanceof Uint8Array &&
       sha(projectionSha256) && sha(opts.capacity_sha256) &&
       digest(projectionBytes)===projectionSha256 && digest(capacityBytes)===opts.capacity_sha256,
       "exact source bytes not verified");
  const decode=(bytes)=>JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(bytes));
  const projection=decode(projectionBytes), capacity=decode(capacityBytes);
  need(exact(projection,["version","form","scope","records"]) && projection.version===1 &&
       projection.form==="snf" && projection.scope===SCOPE &&
       Array.isArray(projection.records) && Array.isArray(capacity?.records), "unexpected projection shape");
  need(Number.isSafeInteger(opts.report_count) && opts.report_count>0 && opts.report_count<=32 &&
       projection.records.length===opts.report_count && capacity.records.length===opts.report_count, "exact cohort count differs");
  const allowed = new Map(), chosen = new Map();let posted=0;
  for (const row of capacity.records) {
    need(identity(row) && !allowed.has(row.report_key), "invalid or repeated capacity report identity");
    allowed.set(row.report_key,lookupTuple(row));
  }
  for (const row of projection.records) {
    need(exact(row,[...KEY,FIELD]) && identity(row) && !chosen.has(row.report_key), "unexpected selected PUF fields or repeated identity");
    const identityPin=allowed.get(row.report_key);
    need(identityPin && lookupTuple(row).every((v,i)=>v===identityPin[i]), "report identity, CCN, jurisdiction or period mismatch");
    const v=row[FIELD];
    need(v===null || Number.isSafeInteger(v) && v>0, "unqualified stored monetary value");
    posted+=Number(v!==null);chosen.set(row.report_key,Object.freeze({...row}));
  }
  need(posted===opts.positive_count && chosen.size-posted===opts.blank_count,"expected value-state counts differ");
  function lookup(query) {
    if(!exact(query,KEY)||!identity(query))return noMeasure("invalid_report_identity");
    const hit=chosen.get(query.report_key);
    if(!hit||!lookupTuple(hit).every((v,i)=>v===lookupTuple(query)[i]))return noMeasure("no_exact_historical_report");
    const amount=hit[FIELD],status=amount===null?"not_reported":"reported_positive";
    return {
      status,
      evidence:{
        label:"Historical adjusted contract personnel expense",
        amount_usd:amount, unit:"USD", fiscal_period:[hit.period_begin,hit.period_end],
        limitation: amount===null ? "Not reported. This does not mean zero." :
          "This is not current spending, maintenance work, supplier revenue or a purchasing signal.",
        report_key:hit.report_key, source_form:"CMS-2540-10", worksheet:"S300002 / 01400 / 00300",
        projection_sha256:projectionSha256,
      },
      csv:[[...HEADERS],[...lookupTuple(hit),amount,status,"USD",projectionSha256]],
    };
  }
  return {status:"synthetic_contract_ready",lookup};
}
/** Inactive development seam: explicit small fixtures only, no approved full-cohort mode. */
export function createSnfContractLaborReportCandidate(admission, ...args) {
  if (admission?.mode!=="synthetic_fixture_only" || admission.public_serving_allowed!==false) return protectedState;
  return resolveBound(...args);
}
