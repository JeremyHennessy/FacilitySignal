import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import {webcrypto} from "node:crypto";

const [original, candidate, publicRoot] = process.argv.slice(2);
assert(original && candidate && publicRoot,"usage: node this.mjs ORIGINAL CANDIDATE PUBLIC_ARTIFACT_ROOT");
const asset=rel=>fs.readFileSync(path.join(publicRoot,"web",rel));
const fixture={"public-directory/hospital.json":asset("public-directory/hospital.json"),
 "hcris-capacity/hospital.json":asset("hcris-capacity/hospital.json"),
 "cms-hospital-fy2024/property-periods.json":asset("cms-hospital-fy2024/property-periods.json"),
 "cms-hospital-fiscal-detail/statement.json":asset("cms-hospital-fiscal-detail/statement.json")};
const live="https://jeremyhennessy.github.io/FacilitySignal/product/";
const tagged=live+"?utm_source=qualification&browser_marker=yes#historical-reports?source=hospital&finance=maintenance&state=AZ";
const clean=live+"#historical-reports?source=hospital&finance=maintenance&state=AZ";
const allowed=Object.keys(fixture);
async function readJS(s,href){
 const loc=new URL(href),ctx=vm.createContext({location:loc,URL,URLSearchParams,TextDecoder,AbortController,crypto:webcrypto,
  document:{getElementById:()=>({}),querySelector:()=>null},window:{addEventListener:()=>{}},
  fetch:async url=>{
   const key=url.split("?")[0].replace("../web/","");
   assert(allowed.includes(key),"unexpected asset "+key);
   return new Response(fixture[key],{headers:{"content-type":"application/json","content-length":String(fixture[key].length)}});
  }});
 const src=fs.readFileSync(s,"utf8");
 assert(src.endsWith('});render();\n')||src.endsWith('});render();'),"changed browser boot delimiter");
 const expose=`
 (async () => {
  baseline={manifest:{jurisdictions:JSON.parse(new TextDecoder().decode(jurisdictionFixture)).records.map(r=>r.state)}};
  const signal=new AbortController().signal;
  const [dir,reports,evidence]=await Promise.all([directory("hospital",signal),historicalReports("hospital",signal),hospitalAmountsForReports(signal)]);
  const items=dir.flatMap(r=>reportRows(reports,r).map(x=>({provider:r,report:x})));
  const match=({source,state,ccn,report})=>{
   const provider=dir.find(r=>r.state===state&&r.ccn===ccn&&r.source===source);
   return provider&&reportRows(reports,provider).find(x=>x.report_key===report);
  };
  return {n:items.length,match,checkQuery:exactHistoricalReportQuery,parseRoute:parse,
   wide:hospitalFiscalMatrix(items,evidence),long:hospitalFinancialCSV(items,evidence,fiscalMeasures.map((_,i)=>i)),
   location:location.href};
 })()`;
 ctx.jurisdictionFixture=fixture["public-directory/hospital.json"];
 return await vm.runInContext(src.replace(/render\(\);\s*$/,"")+"\n"+expose,ctx);
}
const old = await readJS(original,tagged), fixed = await readJS(candidate,tagged), plain=await readJS(candidate,clean);
const csvCollection = x=>JSON.stringify(x);
assert.equal(fixed.n,3561);
assert.equal(fixed.wide.length-1,3561);assert.equal(fixed.long.length-1,3561*38);
assert.equal(fixed.location,tagged);
assert.equal(csvCollection(fixed.wide),csvCollection(plain.wide));assert.equal(csvCollection(fixed.long),csvCollection(plain.long));
assert.equal(old.long[0].includes("report_url"),false);
assert.equal(fixed.long[0].at(-1),"report_url");
const ix=fixed.wide[0].indexOf("report_url");
const byID=new Map();
for(let i=1;i<fixed.wide.length;i++){
 const row=fixed.wide[i], oldRow=old.wide[i], a=new URL(row[ix]),b=new URL(oldRow[ix]);
 assert.equal(b.search,"?utm_source=qualification&browser_marker=yes");
 b.search="";assert.equal(a.href,b.href);
 const hh=new URLSearchParams(a.hash.split("?")[1]);
 assert(fixed.checkQuery(hh));assert.equal(a.hash.split("?")[0],"#historical-report");
 assert.equal([...hh.keys()].sort().join(),"ccn,report,source,state");
 assert.equal(hh.get("ccn"),row[0]);assert.equal(hh.get("state"),row[1]);assert.equal(hh.get("report"),row[3]);
 const x=fixed.match(Object.fromEntries(hh));
 assert(x&&x.period_begin===row[4]&&x.period_end===row[5]);
 assert(!fixed.match({...Object.fromEntries(hh),state:"ZZ"}));
 assert(!fixed.match({...Object.fromEntries(hh),report:"99999999999999999999"}));
 hh.append("report","2");assert(!fixed.checkQuery(hh));
 assert.equal(csvCollection(row.filter((_,k)=>k!==ix)),csvCollection(oldRow.filter((_,k)=>k!==ix)));
 byID.set(row[3],a.href);
}
const states={};
for(let i=1;i<fixed.long.length;i++){
 const r=fixed.long[i];assert.equal(csvCollection(r.slice(0,-1)),csvCollection(old.long[i]));
 assert.equal(r.at(-1),byID.get(r[3]));states[r[9]]=(states[r[9]]??0)+1;
}
console.log(JSON.stringify({reports:fixed.n,matrixLinks:fixed.wide.length-1,measureLinks:fixed.long.length-1,states,wrongStateWrongReportAndDuplicateRefused:fixed.n*3,projectionPaths:allowed}));
