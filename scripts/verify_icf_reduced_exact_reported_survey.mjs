import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import path from "node:path";
const root=process.argv[2]||".", read=p=>readFileSync(path.join(root,p));
const sha=b=>createHash("sha256").update(b).digest("hex");
const raw=read("web/cms-qcor-extension/manifest.json"), m=JSON.parse(raw);
assert.equal(sha(raw),"4f056c74aee5d710400dda02cff06c3350f48fa571c883431c9249439d09afe5");
const app=read("product/product.js").toString(), start=app.indexOf("const icfReducedSid="), end=app.indexOf("function icfReducedGroup(sec",start);
assert.ok(start>=0&&end>start);
const source=m.sources["FS-031"], edition=source.source_sha256;
const {ref,rowRef,rows}=new Function(app.match(/^function fiscalDate.*$/m)[0]+"\n"+
 app.match(/^const extensionQcorSources=.*$/m)[0]+"\n"+
 app.slice(app.indexOf("function extensionQcorKey"),app.indexOf("function extensionQcorBucket"))+
 app.slice(start,end)+"return {ref:icfReducedGroupRef,rowRef:icfReducedRowRef,rows:icfReducedGroupRows}")();
const make=o=>new URLSearchParams({sid:"FS-031",edition,...o}), groups=new Map();
let counted=0, providers=0, refused=0, linked=0, memo=0;
for(const [shard,pin] of Object.entries(m.shards)){
 if(!shard.startsWith("FS-031-"))continue;
 const b=read("web/cms-qcor-extension/shards/"+shard+".json"), d=JSON.parse(b);
 assert.equal(b.length,pin.bytes);assert.equal(sha(b),pin.sha256);assert.equal(d.source_sha256,edition);
 for(const [ccn,o] of Object.entries(d.records)){
  assert.deepEqual(o.directory_candidates,[]);
  providers++;
  const pairs=new Map();
  for(const row of o.rows){
   const [ord,event,date,kind]=row;
   const obj={sid:"FS-031",ccn,event,date,edition};
   assert.deepEqual(rowRef(ccn,row),obj);
   const k=JSON.stringify([event,date]);if(!pairs.has(k))pairs.set(k,[]);
   pairs.get(k).push(row);counted++;if(kind==="memo")memo++;
  }
  for(const [k,sourceRows] of pairs){
   const [event,date]=JSON.parse(k), q=make({ccn,event,date}), direct=ref(q);
   assert.deepEqual(rows(o.rows,direct),sourceRows);linked++;
   const repeated=make({ccn,event,date});repeated.append("event",event);assert.equal(ref(repeated),null);refused++;
   assert.equal(ref(make({ccn,event,date,edition:"0".repeat(64)})),null);refused++;
   groups.set(JSON.stringify([ccn,event,date]),sourceRows);
  }
 }
}
assert.equal(providers,6239);assert.equal(counted,385312);assert.equal(linked,113034);assert.equal(memo,143667);
for(const [event,date,a,b,na,nb] of [["HWLQ11","2025-07-30","10G087","45H307",3,1],["KX0R11","2025-07-23","19G425","33H022",2,2],["Z2OU11","2018-04-11","19G426","39G330",11,1]]){
 const one=groups.get(JSON.stringify([a,event,date])),two=groups.get(JSON.stringify([b,event,date]));
 assert.equal(one.length,na);assert.equal(two.length,nb);
 assert.ok(one.every(r=>!two.some(t=>t[0]===r[0])));
 const q=make({ccn:a,event,date});
 q.set("ccn","000000");assert.equal(groups.has(JSON.stringify([ref(q).ccn,event,date])),false);
}
assert.equal(ref(new URLSearchParams({sid:"FS-031",ccn:"10G087"})),undefined);
for(const bad of [{date:"2025-02-30"},{event:""},{event:" HWLQ11"},{event:"HWLQ11\n"},{ccn:"10g087"},{sid:"FS-025"},{state:"WA"},{report:"actual"}]){
 assert.equal(ref(make({ccn:"10G087",event:"HWLQ11",date:"2025-07-30",...bad})),null);refused++;
}
assert.equal(ref(new URLSearchParams("sid=FS-031&ccn=10G087&event=HWLQ11")),null);
assert.deepEqual(groups.get(JSON.stringify(["01G011","ILEK11","2023-07-13"])).map(r=>r[0]),[44,45]);
assert.deepEqual(groups.get(JSON.stringify(["01G011","ILEK21","2023-07-13"])).map(r=>r[0]),[46,47,48,49,50]);
// Exercise the actual UI function's view, callback, exact export and missing state.
const fake=(...parts)=>({parts,dataset:{},replaceChildren(...a){this.parts=a}});
const viewTables=[];
function fakeTable(headers, rows){
 const attributes=new Map(), headersDom=headers.map(()=>({scope:null}));
 const tableDom={setAttribute(name,value){attributes.set(name,value)}};
 viewTables.push({attributes,headersDom,rows});
 return Object.assign(fake(headers,rows),{
   querySelector(selector){assert.equal(selector,"table");return tableDom},
   querySelectorAll(selector){assert.equal(selector,"thead th");return headersDom}
 });
}
const out=[];
const view=new Function("node","link","route","button","csv","controls","add","n","table","facts",
 "icfReducedGroupRows","extensionQcorFields","extensionQcorKinds",
 app.slice(end,app.indexOf("function renderExtensionQcor",end))+"return icfReducedGroup")(
 fake,fake,(v,p)=>"#"+v+"?"+new URLSearchParams(p),(label,fn)=>({label,fn}),
 (name,payload)=>out.push({name,payload}),fake,(o,...v)=>({parts:[o,...v]}),
 String,fakeTable,fake,rows,source.fields,{memo:"not a citation",nonmemo_tag:"tag row"});
const positive=ref(make({ccn:"10G087",event:"HWLQ11",date:"2025-07-30"}));
const exact=groups.get(JSON.stringify(["10G087","HWLQ11","2025-07-30"]));
const sec=fake(), providerRows=[...exact,...groups.get(JSON.stringify(["01G011","ILEK11","2023-07-13"]))];
view(sec,source,{rows:providerRows},positive);
assert.equal(viewTables.length,1);
assert.equal(viewTables[0].attributes.get("aria-label"),"Retained survey rows");
assert.equal(viewTables[0].headersDom.length,4);
assert.ok(viewTables[0].headersDom.every(th=>th.scope==="col"));
assert.deepEqual(viewTables[0].rows.map(row=>row[0]),["61928","61929","61930"]);
const findButton=r=>!r?null:r.fn?r:(r.parts||[]).map(findButton).find(Boolean);
assert.equal(sec.dataset.ready,"true");
findButton(sec).fn();
assert.equal(out[0].name,"facilitysignal-FS-031-10G087-2025-07-30-row-61928-survey.csv");
assert.deepEqual(out[0].payload[0],["source_id","source_sha256","source_capture","source_ccn","source_state",
 "directory_association","source_ordinal","survey_event_id","survey_date","row_kind"]);
assert.deepEqual(out[0].payload.slice(1).map(r=>r.slice(6)),exact);
assert.ok(out[0].payload.slice(1).every(r=>r[0]==="FS-031"&&r[1]===edition&&r[3]==="10G087"&&r[4]===""));
// Two separate events share this provider/date. Download names must still identify separate evidence.
for(const [event,ordinal] of [["ILEK11",44],["ILEK21",46]]){
 const date="2023-07-13",ccn="01G011",selected=groups.get(JSON.stringify([ccn,event,date]));
 view(sec,source,{rows:selected},ref(make({ccn,event,date})));
 findButton(sec).fn();
 assert.equal(out.at(-1).name,"facilitysignal-FS-031-01G011-2023-07-13-row-"+ordinal+"-survey.csv");
 assert.deepEqual(out.at(-1).payload.slice(1).map(r=>r.slice(6)),selected);
}
view(sec,source,{rows:providerRows},{...positive,date:"2025-07-29"});
assert.equal(findButton(sec),undefined);
assert.match(JSON.stringify(sec.parts),/No other record was substituted/);
console.log(JSON.stringify({sources:["FS-031"],providers,counted,exactGroups:linked,memoRows:memo,refusals:refused,rowsAdmitted:0}));
