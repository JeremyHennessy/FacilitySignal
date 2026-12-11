import fs from "node:fs";
import assert from "node:assert/strict";
const code=fs.readFileSync(process.argv[2],"utf8");
const func=(name)=>{
 const token="function "+name+"(";
 const i=code.indexOf(token);
 assert.equal(code.indexOf(token,i+1),-1);assert.ok(i>=0);
 const j=code.indexOf("\n}",i);assert.ok(j>i);
 return code.slice(i,j+2);
};
const i=code.indexOf("async function compare(");
const j=code.indexOf(" }const selected=String(p.records",i);
assert.ok(j>i);
const branch=code.slice(i,j)+" }throw new Error('unexpected view branch')}";
const defs=code.split("\n").find(s=>s.startsWith("const snfFinancialActive="))+"\n"+
 func("nursingBriefRows")+"\n"+func("nursingBriefExportRows")+"\nasync "+
 func("portfolioNursingBrief")+"\n"+branch;
const prelude=`
const sourcePins={nursing:[0,"release",0,"sha","Directory","beds"]}, pins={"nursing-chain-evidence.json":"chain"},historicalPins={nursing:{payload:"historical",fields:[]}},cyclePin={dataset:"summary",release:"old",source:"cycle",field:"count",processing:"date"};
const nursingRegulatoryOrder=[],nursingDateAxes=[],nursingBriefStates={reported:"Reported"},homeCareEvidenceKinds=["home-health","hospice"],facilityEvidenceKinds=["nursing",...homeCareEvidenceKinds,"hospital"];
const r={source:"nursing",state:"TX",ccn:"001234",name:"Synthetic",release:"release"};
const rr={source:"nursing",state:"AZ",ccn:"005678",name:"Synthetic second",release:"release"};
const report={report_key:"r1",period_begin:"2023-10-01",period_end:"2024-09-30",measures:{}},serial=1;
const need=(x,msg)=>{if(!x)throw Error(msg||"assertion")},key=x=>x.ccn,evidenceKey=key,cap=()=>1;
const signal={throwIfAborted(){},aborted:false};
const route=(view)=>"#"+view,nursingBriefHref=(_,view)=>"#"+view,n=String,sourceLabel=x=>x;
const snfFinancialPin={sha:"fixture-pin",limit:"preview only",label:"Synthetic evidence metric"};
const node=()=>({append(){},before(){},remove(){}}),app=node(),link=node,pagehead=node,panel=node,add=node,controls=node,sharedFacilityEvidenceHref=route;
const chains=async()=>({membership:new Map([[r.ccn,null],[rr.ccn,null]])}),historicalReports=async()=>[report],reportRows=x=>x,cycleEvidence=async()=>new Map([[r.ccn,null],[rr.ccn,null]]),loadNursingRegulatory=async()=>null;
const details=[r,rr].map(record=>({saved:record,record,resolution:"Exact source record"}));
const sharedFacilityEvidenceSelection=q=>q.getAll("providers"),sharedFacilityEvidenceDetails=()=>details;
let loads=0,attempts=0,shown=[],csvRows=[],historyWrites=0;
const history={state:{identity:"fixture"},replaceState(st,title,next){need(st===this.state,"lost state");historyWrites++;location=new URL(next)}};
const namedTable=(id,title,h,rows)=>{shown.push(...rows);return node()};
function button(name,action){action();return node()}function csv(name,rows){csvRows=rows}
async function snfFinancialReports(){attempts++;if(!snfFinancialActive())return;loads++;return {fixture:true}}
function snfFinancialRow(){return {contract_labor_usd:424242}}
`;
const call=`
return (async()=>{
 if(direct) return {direct:nursingBriefRows(r,null,null,[report],null,{fixture:true}).some(x=>x.value===424242)};
 if(shared) await compare({providers:"testing"},signal,1);
 else await portfolioNursingBrief({records:"testing"},details,signal,1,true,false);
 return {loads,attempts,shown,cs:csvRows,href:location.href,historyWrites};
})()`;
const runner=new Function("location","shared","direct",prelude+defs+"\n"+call);
let cases=0,isolated=0,allowed=0;
for(const host of ["localhost","127.0.0.1","[::1]","fixture.invalid"])for(const pin of ["fixture-pin","wrong-pin",""]){
 const u=new URL("http://"+host+"/product/?utm_source=isolation-test#compare?providers=abc");
 if(pin)u.searchParams.set("snf-financial-candidate",pin);
 for(const shared of [true,false]){
  const a=await runner(new URL(u),shared,false),csv=a.cs;
  const active=host!=="fixture.invalid"&&pin==="fixture-pin"&&!shared;
  assert.equal(a.loads,+active);assert.equal(a.attempts,+!shared);
  assert.equal(a.shown.some(row=>row.includes("Historical contract personnel expense")),active);
  assert.equal(csv.slice(1).some(row=>row.includes(424242)),active);
  assert.equal(csv[0].length,shared?17:19);
  assert.ok(csv.some(row=>row.includes("001234"))&&csv.some(row=>row.includes("005678")));
  assert.equal(a.historyWrites,+(shared&&!!pin));
  assert.equal(new URL(a.href).searchParams.get("utm_source"),"isolation-test");
  if(shared){assert.equal(new URL(a.href).searchParams.has("snf-financial-candidate"),false);
    assert.ok(csv.slice(1).every(row=>!row[csv[0].indexOf("facilitysignal_url")].includes("snf-financial-candidate")));isolated++}
  if(active)allowed++;
  cases++;
 }
}
const direct=await runner(new URL("http://localhost/product/?snf-financial-candidate=fixture-pin"),false,true);
assert.equal(direct.direct,true);
console.log(JSON.stringify({cases,isolated,allowed,direct:direct.direct}));

