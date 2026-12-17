const A=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
const [client,data]=process.argv.slice(2),source=fs.readFileSync(client,"utf8");
const get=(p,hash)=>{const raw=fs.readFileSync(path.join(data,p));A.equal(crypto.createHash("sha256").update(raw).digest("hex"),hash);return JSON.parse(raw)};
const cut=(a,b)=>{const i=source.indexOf(a),j=source.indexOf(b,i+1);A.ok(i>=0&&j>i);return source.slice(i,j)};
const [map,join,exportRows]=Function("need","snfPublic",
cut("function route(", "\n")+cut("function nursingBriefHref(", "\n")+
cut("const nursingStatementPin=", "async function nursingStatement(")+
cut("function nursingCostRow(", "function nursingCostText(")+
cut("function nursingExpenseBriefRows(", "function nursingBriefRows(")+
cut("function nursingBriefExportRows(", "\nasync function ")+
"return [nursingStatementMap,nursingExpenseBriefRows,nursingBriefExportRows]"
)(A.ok,()=>true);
const cohort=get("hcris-capacity/snf.json","fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f").records;
const pack=get("cms-snf-expenses/statement.json","f3d7547a84713553d25f863c07eb4e00ac8561d8e84a69b83c1762794ca4ffc7");
const full=new Map([["whole",cohort]]),mapped=map(pack,full),records=new Map(cohort.map(r=>[r.report_key,r]));
const samples={reported:null,reported_zero:null,not_reported:null,split_category:null,negative:null};
for(const [key,a] of mapped){
  const p=records.get(key); let j=join({...p,source:"nursing"},[p],mapped);
  A.equal(j.length,10);
  j.forEach((row,i)=>{
    const held=Boolean(a.mask&(1<<i)),value=a.values[i],state=held?"split_category":value===null?"not_reported":value===0?"reported_zero":"reported";
    A.equal(row.state,state);A.equal(row.value,held?null:value);A.equal(row.unit,"USD");
    const fields=new URLSearchParams(row.href.split("?")[1]);
    A.equal(fields.get("report"),key);A.equal(fields.get("state"),p.state);A.equal(fields.get("ccn"),p.ccn);
    if(!samples[state])samples[state]=[p,i,row];
    if(value<0&&!samples.negative)samples.negative=[p,i,row];
  });
}
A.equal(samples.reported_zero,null); // No zero in the admitted pack; use an explicit synthetic zero for rendering only.
{
 const p=cohort[0],a=mapped.get(p.report_key),mock=new Map([[p.report_key,{...a,mask:0,values:[0,...a.values.slice(1)]}]]);
 const row=join({...p,source:'nursing'},[p],mock)[0]; A.equal(row.state,'reported_zero'); A.equal(row.value,0); samples.reported_zero=[p,0,row];
}
for(const [tag,s] of Object.entries(samples)){
  const [p,i,row]=s;
  const [fields,tuple]=exportRows({...p,source:"nursing",name:"Fixture",release:"Fixture"},[row],"https://jeremyhennessy.github.io/FacilitySignal/product/");
  const m=Object.fromEntries(fields.map((k,i)=>[k,tuple[i]]));
  A.equal(m.directory_ccn,p.ccn);A.equal(m.source_reference,p.report_key);
  A.equal(m.evidence_state,row.state);A.equal(m.value,row.value);
 console.log(tag,p.state,p.ccn,p.report_key,JSON.stringify([m.value,m.evidence_state,m.source_dataset_or_form]));
}
const hit=cohort[0],r={...hit,source:"nursing"};
for(const wrong of [{...r,ccn:"999999"},{...r,state:"ZZ"},{...r,source:"hospital"}])A.throws(()=>join(wrong,[hit],mapped),/No exact nursing statement/);
A.throws(()=>join(r,[{...hit,period_end:"2000-01-01"}],mapped),/No exact nursing statement/);
const failed=(change,pattern)=>{const cp=structuredClone(pack);change(cp.records);A.throws(()=>map(cp,full),pattern)};
failed(z=>{z[1]=z[0]},/Expense identity/);
failed(z=>{z[0][0][2]="ZZ"},/Expense identity/);
failed(z=>{z[0][1][5]+=1},/Overall expense balance/);
failed(z=>{z[0][2]=32},/Expense identity/);
failed(z=>{z[0][1][9]=0},/Nursing expense totals/);
console.log("134080 signed-value/source links matched; nine adversarial checks passed");
