// Verify all 32 already-admitted FS-025 shards and run the actual candidate helpers.
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import assert from "node:assert/strict";
import vm from "node:vm";
const [jsPath, root] = process.argv.slice(2);
assert(jsPath && root, "node <test> product/product.js web/cms-qcor-extension");
const text=readFileSync(jsPath,"utf8"), sha=b=>createHash("sha256").update(b).digest("hex");
const run=(from,to)=>{const a=text.indexOf(from),b=text.indexOf(to,a+1);assert(a>=0&&b>a);return text.slice(a,b)};
class Element {
 constructor(tag,cls,txt){this.tag=tag;this.cls=cls;this.txt=txt;this.kids=[];this.dataset={};}
 append(...nodes){this.kids.push(...nodes.filter(Boolean));}
 replaceChildren(...nodes){this.kids=nodes;}
}
const ui = {
 URLSearchParams,
 node:(...x)=>new Element(...x), n:x=>String(x), controls:()=>new Element("toolbar"),
 facts:rows=>({tag:"facts",rows}), namedTable:(id,label,headers,rows)=>({tag:"table",id,label,headers,rows}),
 add:(el,...kids)=>(el.append(...kids),el), link:(label,href)=>({tag:"link",label,href}),
 button:(label,fn)=>({tag:"button",label,fn}),
 csv:(name,rows)=>ui.exported={name,rows},
};
const code = run("function route(view,p={}){","function parse()")+
 run('const extensionQcorPin=',"async function extensionQcorManifest(")+
 run("const extensionAscParams=", "function renderExtensionQcor(")+
 "\nObject.assign(globalThis,{route,extensionQcorBucket,extensionQcorPin,extensionAscEventKey,extensionAscEventRequest,extensionAscEventRows,extensionAscEventView,extensionAscEventUnavailable});";
vm.runInNewContext(code,ui);
const mDoc=readFileSync(root+"/manifest.json");
assert.equal(sha(mDoc),ui.extensionQcorPin);
const m=JSON.parse(mDoc), sid="FS-025", edition=m.sources[sid], pin=edition.source_sha256;
const ordinals=new Set();let groups=0,obs=0,ids=0,refs=0,files=0,largest=0,neg=0,view=null,crossId=0;const eventProviders=new Map;
for (const [name,p] of Object.entries(m.shards).filter(([_,x])=>x.source_id===sid||_.startsWith(sid+"-"))) {
 const bytes=readFileSync(root+"/shards/"+name+".json");
 assert.equal(sha(bytes),p.sha256);assert.equal(bytes.length,p.bytes);files++;
 const block=JSON.parse(bytes);
 assert.equal(block.bucket,name);assert.equal(block.source_id,sid);assert.equal(block.source_sha256,pin);
 let kept=0;
 for(const [ccn,v] of Object.entries(block.records)){
  ids++;assert.equal(ui.extensionQcorBucket(sid,ccn),name);
  assert.equal(v.directory_candidates.length,0);
  const independent=new Map();
  for(const row of v.rows){
   assert(!ordinals.has(row[0]));ordinals.add(row[0]);obs++;kept++;
   const k=JSON.stringify([row[1],row[2]]);
   if(!independent.has(k))independent.set(k,[]);
   independent.get(k).push(row);
  }
  for (const [k,expected] of independent){
   const [event,date]=JSON.parse(k),ref=ui.extensionAscEventKey(sid,ccn,event,date,pin);
   groups++;largest=Math.max(largest,expected.length);assert(ref);
   const url=ui.route("additional-regulatory",ref);
   assert.deepEqual(JSON.parse(JSON.stringify(ui.extensionAscEventRequest(url))),{sid,ccn,asc_event:event,asc_date:date,asc_pin:pin});
   assert.deepEqual(ui.extensionAscEventRows(v,ref),expected);refs++;
   assert.equal(ui.extensionAscEventRows(v,{...ref,asc_event:"MISSING-XYZ"}).length,0);neg++;
   assert.equal(ui.extensionAscEventRows(v,{...ref,asc_date:"1900-01-01"}).length,0);neg++;
   if(eventProviders.has(event)&&eventProviders.get(event)!==ccn)crossId++;
   else eventProviders.set(event,ccn);
   if(ccn==="01C0001056"&&event==="1E316F-H1")view={ref,v,expected,url,other:independent};
  }
 }
 assert.equal(kept,p.rows);assert.equal(Object.keys(block.records).length,p.provider_keys);
}
assert.deepEqual([files,ids,obs,groups,refs,largest,neg],[32,4482,61443,13755,13755,67,27510]);
assert.equal(view.ref.asc_date,"2026-02-11");
assert.deepEqual(view.expected.map(x=>x[0]),[388,389,390,391,392]);
assert(view.other.has('["1E316F-L1","2026-02-11"]'),"same-day different event control");
for (const href of [
 view.url.replace(pin,"0".repeat(64)),view.url+"&asc_event=1E316F-H1",view.url+"&ccn=01C0001056",
 view.url+"&junk=1",view.url+"&sid=FS-025",view.url+"&asc_pin="+pin,
 view.url.replace("FS-025","FS-028"),view.url.replace("01C0001056","1C0001056"),
 view.url.replace("asc_date=2026-02-11","asc_date=2026-02-31"),
 view.url.replace("1E316F-H1","1e316f-h1"),view.url.replace("1E316F-H1","%20"),
 view.url.replace("&asc_event=1E316F-H1",""),view.url.replace("&asc_date=2026-02-11",""),
 view.url.replace("&asc_pin="+pin,""),view.url.replace("sid=FS-025&","")
]) {assert.equal(ui.extensionAscEventRequest(href),null);neg++;}
assert.equal(ui.extensionAscEventRequest("#additional-regulatory?sid=FS-025&ccn=01C0001056"),undefined);
const card=new Element("section");
ui.extensionAscEventView(card,view.ref,view.v,edition);
assert.equal(card.dataset.ready,"true");
const table=card.kids.find(x=>x.id==="asc-survey-event-rows");
assert.equal(table.rows.length,5);assert.equal(table.rows[0][3],"Memo (not a deficiency citation)");
const ctl=card.kids.find(x=>x.tag==="toolbar");
assert.equal(ctl.kids[0].href,"#additional-regulatory?sid=FS-025&ccn=01C0001056");
ctl.kids[1].fn();
assert.equal(ui.exported.rows.length,6);
assert.equal(ui.exported.rows[0].join(","),"source_id,source_sha256,source_capture,source_ccn,source_state,directory_association,source_ordinal,survey_event_id,survey_date,row_kind");
for(const [i,row] of view.expected.entries()){
 const exportRow=ui.exported.rows[i+1];
 assert.equal(exportRow.slice(0,6).join("|"),[sid,pin,edition.source_capture,view.ref.ccn,"","No applicable directory family; source-native only"].join("|"));
 assert.equal(exportRow.slice(6).join("|"),row.join("|"));
}
ui.extensionAscEventView(card,{...view.ref,asc_date:"1900-01-01"},view.v,edition);
assert.equal(card.dataset.ready,"invalid");
assert(!card.kids.some(x=>x.tag==="table"||x.tag==="toolbar"));
console.log(JSON.stringify({files,ids,obs,groups,refs,largest,neg,crossId,renderCsv:"pass"}));