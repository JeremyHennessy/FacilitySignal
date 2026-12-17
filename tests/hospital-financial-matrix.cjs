// Run with node tests/hospital-financial-matrix.cjs [restored web directory].
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const js=fs.readFileSync(path.join(__dirname,"../product/product.js"),"utf8");
const cut=(a,b)=>js.slice(js.indexOf(a),js.indexOf(b,js.indexOf(a)+1));
const location={href:"https://jeremyhennessy.github.io/FacilitySignal/product/#historical-reports"};
const matrix=Function("location","need",cut("function route(","\n")+cut("const hospitalFiscalPin=","function fiscalSource(")+cut("function hospitalAmountsFor(","const showHospitalAmount")+cut("function hospitalFiscalMatrix(","function hospitalFinancialCSV(")+"return hospitalFiscalMatrix")(location,assert.ok);
const report={ccn:"012345",state:"AL",period_begin:"2023-07-01",period_end:"2024-06-30",report_key:"123456"};
const item=x=>({provider:{ccn:x.ccn,state:x.state,source:"hospital",name:"Example"},report:x});
const row={x:report,amounts:[null,0,-10,...Array(13).fill(3)],details:Array(22).fill(1)};
const test=new Map([[report.report_key,row]]);
assert.deepEqual(matrix([item(report)],test)[1].slice(6,9),[null,0,-10]);
assert.throws(()=>matrix([item(report),item(report)],test),/duplicate/);
assert.throws(()=>matrix([item({...report,state:"NY"})],test),/mismatch/);
row.details=null;
assert.throws(()=>matrix([item(report)],test),/Incomplete/);
if(process.argv[2]){
 const read=file=>JSON.parse(fs.readFileSync(path.join(process.argv[2],file))).records;
 const reports=read("hcris-capacity/hospital.json");
 const costs=read("cms-hospital-fy2024/property-periods.json"),detail=read("cms-hospital-fiscal-detail/statement.json");
 const evidence=new Map(reports.map(x=>[x.report_key,{x}]));
 for(const [[key],values] of costs)evidence.get(key).amounts=values.map(v=>v===null?null:Number(v));
 for(const [[key],values] of detail)evidence.get(key).details=values.slice(15).concat(values.slice(0,15));
 const [header,...rows]=matrix(reports.map(item),evidence);
 assert.equal(rows.length,3561);
 assert.equal(new Set(header).size,48);
 let count=0;
 rows.forEach((r,i)=>{
  const x=reports[i],u=new URL(r[44]),q=new URLSearchParams(u.hash.split("?")[1]);
  assert.equal(u.hash.split("?")[0],"#historical-report");
  for(const k of ["ccn","state","report"])assert.equal(q.get(k),k==="report"?x.report_key:x[k]);
  count+=r.slice(6,44).filter(v=>v!==null).length;
 });
 assert.equal(count,105069);
 console.log(rows.length,count);
}
