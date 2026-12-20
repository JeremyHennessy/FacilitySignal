import assert from "node:assert/strict";
const sources=["function nursingCostCSV(items,data){\n const pin=nursingStatementPin,meta=pin.header;\n return [[...meta.keys,\"provider\",\"form\",\"source_sha256\",\"statement_sha256\",\"amount_basis\",\"report_url\",\n   ...nursingCostIDs.flatMap((id,i)=>[id,id+\"_state\",id+\"_coordinate\"])],\n  ...items.map(item=>{\n   const {provider:r,report:x}=item,a=nursingCostRow(data,item);\n   const url=new URL(route(\"historical-report\",{source:r.source,state:r.state,ccn:r.ccn,report:x.report_key}),location.href);\n   return [...a.identity,r.name,meta.form,meta.source,pin.sha,\"As filed for this reporting complex and fiscal period\",url.href,\n    ...nursingCostIDs.flatMap((_,i)=>[a.values[i],nursingCostState(a,i),meta.coordinates[i].join(\"/\")])]\n  })]\n}","function nursingCostCSV(items,data){\n const pin=nursingStatementPin,meta=pin.header;\n return [[...meta.keys,\"provider\",\"form\",\"source_sha256\",\"statement_sha256\",\"amount_basis\",\"report_url\",\n   ...nursingCostIDs.flatMap((id,i)=>[id,id+\"_state\",id+\"_coordinate\"])],\n  ...items.map(item=>{\n   const {provider:r,report:x}=item,a=nursingCostRow(data,item);\n   const url=new URL(route(\"historical-report\",{source:r.source,state:r.state,ccn:r.ccn,report:x.report_key}),location.href);\n   url.search=\"\";\n   return [...a.identity,r.name,meta.form,meta.source,pin.sha,\"As filed for this reporting complex and fiscal period\",url.href,\n    ...nursingCostIDs.flatMap((_,i)=>[a.values[i],nursingCostState(a,i),meta.coordinates[i].join(\"/\")])]\n  })]\n}"];
const shared="function route(view,p={}){const s=new URLSearchParams();for(const [k,v] of Object.entries(p))if(v!==\"\"&&v!==undefined&&v!==null)s.set(k,String(v));return \"#\"+view+(s.size?\"?\"+s:\"\")}\nfunction nursingCostRow(data,{provider:r,report:x}){\n const a=data.get(x.report_key);\n need(a&&r.source===\"nursing\"&&x.ccn===r.ccn&&x.state===r.state&&nursingStatementPin.header.keys.every((k,i)=>a.identity[i]===x[k]),\"No exact nursing statement\");\n return a\n}\nfunction nursingCostState(a,i){\n const v=a.values[i];\n return a.mask&(1<<i)?\"split\":v===null?\"missing\":v<0?\"negative\":v===0?\"zero\":\"positive\"\n}";
const nursingCostIDs=["buildings","equipment","plant","laundry","housekeeping","salaries","other","trial_balance","total_costs","charges"];
const pin={sha:"synthetic-payload-digest",header:{source:"synthetic-source-digest",form:"CMS-2540-10",keys:["report_key","ccn","state","period_begin","period_end"],coordinates:nursingCostIDs.map((x,i)=>[x,"row",String(i)])}};
const provider={source:"nursing",state:"AL",ccn:"015464",name:"Public fixture"};
const report={report_key:"1450316",ccn:"015464",state:"AL",period_begin:"2024-07-01",period_end:"2025-06-30"};
const item={provider,report};
const need=(v,m)=>{if(!v)throw Error(m)};
const map=new Map([[report.report_key,{identity:pin.header.keys.map(k=>report[k]),values:[124,null,-4,0,42,1,2,3,4,5],mask:2}]]);
function run(src,location,items=[item]){
 return Function("location","nursingStatementPin","nursingCostIDs","items","data","need",shared+"\n"+src+"\nreturn nursingCostCSV(items,data)")(new URL(location),pin,nursingCostIDs,items,map,need);
}
const base="https://jeremyhennessy.github.io/FacilitySignal/product/", fragment="#historical-reports?source=nursing&snf_cost=plant&state=AL";
let checks=0;const eq=(a,b)=>{assert.deepEqual(a,b);checks++};
for(const search of ["","?utm_source=chatgpt.com","?utm_source=work&view=review","?campaign=tagged&campaign=twice","?a=1&b=2"]){
 const before=run(sources[0],base+search+fragment), after=run(sources[1],base+search+fragment), index=after[0].indexOf("report_url");
 eq(index,10);eq(after[0],before[0]);eq(after[1].filter((x,i)=>i!==index),before[1].filter((x,i)=>i!==index));
 const u=new URL(before[1][index]), v=new URL(after[1][index]);
 eq(u.search,search);eq(v.search,"");eq(v.origin,u.origin);eq(v.pathname,"/FacilitySignal/product/");eq(v.hash,u.hash);
 eq(v.hash,"#historical-report?source=nursing&state=AL&ccn=015464&report=1450316");
 const q=Object.fromEntries(after[0].map((key,i)=>[key,after[1][i]]));
 eq(q.ccn,"015464");eq(q.statement_sha256,pin.sha);eq(q.form,"CMS-2540-10");eq(q.plant,-4);eq(q.plant_state,"negative");eq(q.equipment_state,"split");
 eq(run(sources[1],base+search+fragment,[]).length,1);
}
console.log(checks+" exact nursing CSV report-link checks");