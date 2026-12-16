import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {join} from "node:path";
import vm from "node:vm";

const root=process.argv[2];
const selectArchived=(rows,p)=>ctx.distributionSelection(rows,p,pack);
const source=readFileSync(join(root,"product/product.js"),"utf8");
const raw=readFileSync(join(root,"web/institutional-water/evidence.json"));
const pack=createHash("sha256").update(raw).digest("hex");
assert.equal(pack,"2044e2a4d1ee3f8fb16d92f728cde8b181ab28859f40c80e11efae6903bdc6fc");
const d={...JSON.parse(raw),measurementDigest:pack};
function part(start,end){
 const a=source.indexOf(start),b=source.indexOf(end,a);
 assert.ok(a>=0&&b>a);
 return source.slice(a,b)
}
const ctx=vm.createContext({need:(ok,msg)=>assert.ok(ok,msg)});
vm.runInContext([
 part("const sourcePins=","const pins="),"const keys=Object.keys(sourcePins);",
 part("function fiscalDate(","\n"),
 part("const waterPin=","const waterFamilies="),
 part("function waterValues(","function waterOptions("),
 part("const waterExactFamilies=","function waterExactDetail("),
 part("function cityEditionRows(","function cityChanges("),
 part("function distributionSelection(","function waterDistribution(")
].join("\n"),ctx);
assert.equal(vm.runInContext('originalWaterPin.sha',ctx),pack);
const sites=ctx.waterIndex(d);
const unique=new Map();
let associations=0;
for(const site of sites){
 for(const [family,rows] of Object.entries(site.records)){
  const keys=unique.get(family)||new Set();
  unique.set(family,keys);
  const columns=d.columns[family];
  assert.equal(columns[0],"row");
  for(const row of rows){
   const record=row[0];
   assert.equal(row.length,columns.length);
   assert.equal(ctx.waterExactSelection(d,site,{family,record,pack}),row);
   if(family==="FS-189")assert.equal(row[1].split(".")[0],site.bin_bbl.split("/")[1]);
   if(family==="FS-188")assert.equal(row[1]+"/"+row[2],site.bin_bbl);
   keys.add(record);
   associations++;
  }
 }
}
const counts=Object.fromEntries([...unique].map(([family,keys])=>[family,keys.size]));
assert.deepEqual(counts,d.summary.records);
const supply=d.distribution.map(r=>ctx.waterValues(r,d.columns["FS-184"]));
assert.equal(new Set(supply.map(r=>r.row)).size,18152);
for(const r of supply)assert.equal(selectArchived(supply,{pack,record:r.row}),r);
const measurement=supply[0],ref={pack,record:measurement.row};
assert.throws(()=>selectArchived([measurement,measurement],ref));
assert.throws(()=>selectArchived(supply,{...ref,pack:"0".repeat(64)}));
assert.throws(()=>selectArchived(supply.slice(1),ref));
assert.throws(()=>ctx.waterExactSelection(d,sites[0],{...ref,family:"FS-184"}));
assert.equal(supply.filter(r=>r.resultstatus==="Warning").length,14);
assert.equal(supply.filter(r=>!r.borough).length,7687);
const days=[...new Set(supply.map(r=>r.sampledatetime.split("T")[0]))].sort();
assert.equal(days.length,30);
const rowIds=rows=>Array.from(rows,r=>r.row);
assert.equal(ctx.waterDistributionRows(supply,{}).length,18152);
for(const from of days)for(const to of days.filter(day=>day>=from)){
 const allowed=new Set(days.filter(day=>day>=from&&day<=to));
 assert.deepEqual(new Set(rowIds(ctx.waterDistributionRows(supply,{sample_from:from,sample_to:to}))),
  new Set(supply.filter(r=>allowed.has(r.sampledatetime.split("T")[0])).map(r=>r.row)));
}
const warnings=supply.filter(r=>!r.borough&&r.sample_type==="Prefinished"&&r.resultstatus==="Warning");
for(const event of warnings){
 const day=event.sampledatetime.split("T")[0],f={sample_from:day,sample_to:day,boro:"unreported",sample_type:"Prefinished",resultstatus:"Warning"};
 const filtered=ctx.waterDistributionRows(supply,f);
 assert.deepEqual(new Set(rowIds(filtered)),new Set(warnings.filter(r=>r.sampledatetime.startsWith(day+"T")).map(r=>r.row)));
 assert.equal(selectArchived(filtered,{record:event.row,pack}),event);
 assert.throws(()=>selectArchived(ctx.waterDistributionRows(supply,{...f,sample_from:"2026-10-01",sample_to:"2026-10-01"}),{record:event.row,pack}));
}
assert.equal(ctx.waterDistributionRows(supply,{sample_from:days[0]}).length,supply.length);
assert.equal(ctx.waterDistributionRows(supply,{sample_to:days.at(-1)}).length,supply.length);
assert.equal(ctx.waterDistributionRows(supply,{sample_to:"2026-08-31"}).length,0);
for(const p of [{sample_from:"2026-02-30"},{sample_to:"2026-9-01"},{sample_from:"2026-09-02",sample_to:"2026-09-01"}])
 assert.throws(()=>ctx.waterDistributionRows(supply,p));
console.log(JSON.stringify({sampleDateIntervals:days.length*(days.length+1)/2,days,warnDays:new Set(warnings.map(r=>r.sampledatetime.slice(0,10))).size}));
console.log(JSON.stringify({sites:sites.length,associations,counts,measurements:supply.length,pack}));
vm.runInContext(part("function cityPermitIndex(","function cityPermits("),ctx);
const permits=ctx.cityPermitIndex(d,sites);
const tally=rows=>[rows.length,new Set(rows.map(r=>r.job_filing_number)).size,new Set(rows.map(r=>r.pair)).size,new Set(rows.flatMap(r=>r.linked.map(s=>s.row))).size];
assert.equal(new Set(permits.map(r=>r.row)).size,7261);
for(const rec of permits){
 assert.ok(rec.linked.length);
 for(const s of rec.linked)assert.equal(ctx.waterExactSelection(d,s,{family:"FS-192",record:rec.row,pack}),rec.source);
}
assert.deepEqual(tally(permits),[7261,3521,183,192]);
for(const [trade,expected] of Object.entries({Plumbing:[1225,608,115,123],"Mechanical Systems":[1189,739,126,135],Sprinklers:[1096,518,70,77],"Boiler Equipment":[159,99,64,69]})){
 assert.deepEqual(tally(ctx.cityPermitRows(permits,{trade})),expected);
}
assert.equal(ctx.cityPermitRows(permits,{trade:"Plumbing",reason:"Initial Permit"}).length,775);
assert.equal(ctx.cityPermitRows(permits,{trade:"Plumbing",reason:"Renewal Permit with Changes"}).length,112);
assert.equal(ctx.cityPermitRows(permits,{trade:"Plumbing",reason:"Renewal Permit Without Changes"}).length,338);
const pick=permits.find(r=>r.linked.length>1);
assert.ok(ctx.cityPermitRows(permits,{q:pick.linked[1].facname}).includes(pick));
console.log(JSON.stringify({permits:tally(permits),plumbing:tally(ctx.cityPermitRows(permits,{trade:"Plumbing"}))}));

const before=[["a","one"],["b","two"],["c","two"],["d",null]];
const after=[["new","one"],["other","two"],["x","three"],["d",""]];
assert.deepEqual(JSON.parse(JSON.stringify(ctx.cityEditionRows(before,after))),[
 ["Current only",after[2]],["Current only",after[3]],["December 14 only",before[1]],["December 14 only",before[3]]
]);
for(const group of Object.values(d.properties))for(const rows of Object.values(group))
 assert.equal(ctx.cityEditionRows(rows,rows.map((r,i)=>["rekey-"+i,...r.slice(1)]).reverse()).length,0);
