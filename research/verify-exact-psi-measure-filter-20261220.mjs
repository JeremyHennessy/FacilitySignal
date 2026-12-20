import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {patchPsiExactMeasure} from './exact-psi-measure-filter-candidate-20261220.mjs';
const [js,shard]=process.argv.slice(2),bytes=fs.readFileSync(shard);
if(createHash("sha256").update(bytes).digest("hex")!=="50e2b8ad9490288e51a7e55cb41f7b766e7e1f998f1590f4dedaf96b2a0866e8")throw Error("Wrong exact shard");
verify(fs.readFileSync(js,"utf8"),JSON.parse(bytes),patchPsiExactMeasure);
function verify(source,raw,patch){
 const k="remaining-psi-precision",catalog=patch(source);
 let checks=0;
 const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify([a,b]).slice(0,360));checks++};
 const has=(s,p)=>{if(!s)throw Error(p);checks++};
 const first=catalog.indexOf("const finalCatalogPacks="),code=catalog.slice(first,catalog.indexOf("async function appendFinalCatalog",first));
 function node(tag,css,value){return {tag,value,children:[],classList:{add(){}},append(...x){this.children.push(...x)},replaceChildren(...x){this.children=x},get lastElementChild(){return this.children.at(-1)},insertBefore(x,y){this.children.splice(this.children.indexOf(y),0,x)},addEventListener(k,fn){this[k]=fn},scrollIntoView(){}}}
 function field(label,name,value,choices){const input={value,choices};return {label,name,input,querySelector:()=>input}}
 const exports=[];
 const {finalCatalogSpecs,finalCatalogTable}=new Function("node","field","add","button","need","csv","table","n","generalValue",code+"; return {finalCatalogSpecs,finalCatalogTable};")(node,field,(first,...x)=>{first.append(...x);return first},(value,fn)=>({value,fn}),(ok,msg)=>{if(!ok)throw Error(msg)},(name,cells)=>exports.push({name,cells}),(headers,rows)=>({headers,rows}),String,String);
 const rows=raw.rows.map(([o,...inds])=>[o,inds.map(i=>raw.dictionary[i]),raw.group]);
 const fields=finalCatalogSpecs[k].fields.map(field=>({field,unit:"Literal"}));
 const m={sources:{[k]:{fields,edition:"2026-11-12",dataset_id:"muwa-iene",source_sha256:raw.source_sha256},"remaining-reh-imaging-national":{fields:finalCatalogSpecs["remaining-reh-imaging-national"].fields.map(field=>({field}))}}};
 const sec=node("div");finalCatalogTable(sec,m,k,rows);
 const [form,result]=sec.children,[search,sort,measure]=form.children;
 eq(measure.name,"final_catalog_measure");eq(rows.length,1947);
 const independent=[...new Set(raw.rows.map(r=>raw.dictionary[r[8]]))].sort();
 eq(independent.length,11);eq(measure.input.choices.slice(1).map(a=>a[0]),independent);
 function submit(){form.submit({preventDefault(){}})}
 function verifyExport(expected){
  result.children[1].fn();const out=exports.at(-1);
  eq(out.name,"facilitysignal-remaining-psi-precision.csv");
  eq(out.cells[0],["Source edition","Dataset ID","Source SHA-256","Source ordinal",...fields.map(f=>f.field)]);
  eq(out.cells.slice(1),expected.map(([o,v])=>["2026-11-12","muwa-iene",raw.source_sha256,o,...v]));
  has(result.children[0].value.startsWith(String(expected.length)+" matching"),"wrong displayed count");
 }
 verifyExport(rows);
 for(const id of independent){measure.input.value=id;submit();const expected=rows.filter(r=>r[1][7]===id);eq(expected.length,177);verifyExport(expected);}
 measure.input.value="PSI_03";search.input.value="HOSPITAL";sort.input.value="field:1";submit();
 verifyExport(rows.filter(([o,v])=>v[7]==="PSI_03"&&v.some(x=>x.toLowerCase().includes("hospital"))).sort((a,b)=>a[1][1].localeCompare(b[1][1])||a[0]-b[0]));
 search.input.value="no such facility 20261220";submit();has(result.children[1].disabled,"empty results export enabled");
 measure.input.value="PSI_0";let rejected=false;try {submit()} catch(e){rejected=e.message==="Invalid exact patient-safety measure";}has(rejected,"partial measure accepted");
 const bench=node("div");finalCatalogTable(bench,m,"remaining-reh-imaging-national",[]);eq(bench.children[0].children.some(x=>x.name==="final_catalog_measure"),false);
 console.log(checks+" checks");
}
