import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import path from "node:path";
const root=process.argv[2]||".", file=(p)=>readFileSync(path.join(root,p));
const hash=(b)=>createHash("sha256").update(b).digest("hex"), opener=(p)=>JSON.parse(file(p).toString("utf8"));
const product=file("product/product.js").toString("utf8"), manifest=opener("web/cms-qcor-opo/manifest.json"), raw=file("web/cms-qcor-opo/shards/observations.json"), rows=JSON.parse(raw).rows;
assert.equal(hash(file("web/cms-qcor-opo/manifest.json")),"b72d9c8849219baeda87b2afeabc70f1ec2102e87d04e5398c75300844b6ec7a");
assert.equal(hash(raw),manifest.shards.observations.sha256);
assert.equal(raw.length,manifest.shards.observations.bytes);
const start=product.indexOf("const opoSurveyKeys="),end=product.indexOf("function opoLimit",start);
assert.ok(start>=0&&end>start);
const helpers=new Function(product.match(/^function fiscalDate.*$/m)[0]+"\n"+product.match(/^const opoPin=.*$/m)[0]+"\n"+product.match(/^const opoProvider=.*$/m)[0]+"\n"+product.slice(start,end)+"return {opoSurveyRef,opoSurveyRowRef,opoSurveyMatches,opoSurveyRegistryReturn};")();
const {opoSurveyRef:parse,opoSurveyRowRef:ref,opoSurveyMatches:match,opoSurveyRegistryReturn:back}=helpers;
const edition=manifest.source.source_sha256, prefix="#opo-regulatory?", make=q=>new URLSearchParams(q);
assert.equal(parse(make({state:"HI",ccn:"12P001"})),undefined);
const g=new Map();let refusals=0;
for(const row of rows){
 const key=ref(row), expected={state:row[6],ccn:row[1],event:row[2],date:row[3],edition};
 assert.deepEqual(key,expected);assert.deepEqual(parse(make(expected)),expected);
 const p=make(expected).toString();
 if(!g.has(p))g.set(p,[]);g.get(p).push(row);
 const bads={state:expected.state==="ZZ"?"YY":"ZZ",ccn:expected.ccn==="99P999"?"98P999":"99P999",event:expected.event==="NONMATCH"?"NEVER":"NONMATCH",date:expected.date==="2010-02-11"?"2010-02-12":"2010-02-11",edition:"0".repeat(64)};
 for(const [k,v] of Object.entries(bads)){
  const candidate=parse(make({...expected,[k]:v}));
  assert.ok(!candidate||!match(row,candidate));refusals++;
  const d=make(expected);d.append(k,expected[k]);assert.equal(parse(d),null);refusals++;
 }
 assert.deepEqual(back(prefix+p,row[1],row[6],[row]),expected);
 assert.equal(back(prefix+p,row[1],"ZZ",[row]),null);
 assert.equal(back("https://example.invalid/"+prefix+p,row[1],row[6],[row]),null);
 assert.equal(back(prefix+p,row[1],row[6],[]),null);
 assert.equal(parse(make({...expected,unexpected:"x"})),null);refusals++;
}
assert.equal(g.size,263);assert.equal(rows.length,917);assert.equal(refusals,10087);
assert.equal([...g.values()].filter(gr=>gr.every(x=>x[5]==="memo")).length,109);
const a=g.get(make({state:"HI",ccn:"12P001",event:"233731-H1",date:"2026-07-01",edition}).toString());
assert.deepEqual(a.map(x=>[x[0],x[5]]),[[4,"memo"],[5,"memo"],[6,"nonmemo_tag"]]);
for(const [p,v] of g){
 const key=parse(new URLSearchParams(p));
 const selected=rows.filter(row=>match(row,key));
 assert.deepEqual(selected.map(x=>x[0]),v.map(x=>x[0]));
 assert.equal(new Set(v.map(x=>x[8])).size,1);
}
console.log(JSON.stringify({source:"FS-021 OPO",rows:917,groups:263,tagged_groups:154,memo_only_groups:109,selector_refusals:refusals,fixture_ordinals:[4,5,6]}));
const timeline=product.slice(product.indexOf("function opoTimelineGroups"),product.indexOf("function opoTimelinePanel"));
assert.ok(timeline.includes("const opoTimelineCsvFields"));
const models=new Function(product.match(/^function fiscalDate.*$/m)[0]+"\n"+product.match(/^const opoPin=.*$/m)[0]+"\n"+product.match(/^const opoProvider=.*$/m)[0]+"\n"+product.slice(start,end)+timeline+"\nreturn {opoTimelineGroups,opoTimelineRows,opoTimelineCsvFields};")();
const byProvider=new Map();
for(const row of rows) {
 const k=JSON.stringify([row[6],row[1],row[8]]), event=JSON.stringify([row[3],row[2]]);
 if(!byProvider.has(k))byProvider.set(k,new Map());
 if(!byProvider.get(k).has(event))byProvider.get(k).set(event,[]);
 byProvider.get(k).get(event).push(row);
}
assert.equal(byProvider.size,58);
assert.equal([...byProvider.values()].reduce((n,x)=>n+x.size,0),263);
assert.ok([...byProvider.values()].every(x=>x.size>1));
assert.equal(Math.max(...[...byProvider.values()].map(x=>x.size)),10);
let selectedCount=0;
for(const [p,v] of g){
 const q=parse(new URLSearchParams(p)), ordinal=v[0][8];
 const b=byProvider.get(JSON.stringify([q.state,q.ccn,ordinal])), x=models.opoTimelineGroups(rows,q);
 const sorted=[...b].map(([key,a])=>[...JSON.parse(key),a]).sort((a,b)=>(a[0]<b[0]?1:a[0]>b[0]?-1:a[1]<b[1]?-1:a[1]>b[1]?1:0));
 assert.deepEqual(x.map(m=>[m.ref.date,m.ref.event,m.ordinals]),sorted.map(([d,e,a])=>[d,e,a.map(x=>x[0])]));
 const exp=models.opoTimelineRows(x,q,manifest.source.source_capture);
 assert.deepEqual(exp,sorted.map(([d,e,a])=>["FS-021",edition,manifest.source.source_capture,q.state,q.ccn,e,d,a.length,a.filter(x=>x[5]==="memo").length,a.filter(x=>x[5]==="nonmemo_tag").length,a.map(x=>x[0]).join(";"),e===q.event&&d===q.date?"yes":"no"]));
 assert.equal(exp.filter(row=>row.at(-1)==="yes").length,1);
 assert.deepEqual(models.opoTimelineGroups(rows,{...q,edition:"0".repeat(64)}),[]);
 assert.deepEqual(models.opoTimelineGroups(rows,{...q,event:"NON-EXISTENT"}),[]);
 selectedCount++;
}
assert.equal(selectedCount,263);
const anchor=ref(a[0]);
const controls=[
 [1000,anchor.ccn,"OTHER-SAME-DAY",anchor.date,"E1234","nonmemo_tag",anchor.state,"qualified_postal_code",a[0][8]],
 [1001,anchor.ccn,"OTHER-REGISTRY","2025-01-01","E1234","nonmemo_tag",anchor.state,"qualified_postal_code",a[0][8]+1],
 [1002,anchor.ccn,"OTHER-STATE","2025-01-01","E1234","nonmemo_tag","CA","qualified_postal_code",a[0][8]],
 [1003,"12P002","OTHER-CCN","2025-01-01","E1234","nonmemo_tag",anchor.state,"qualified_postal_code",a[0][8]]
];
assert.deepEqual(models.opoTimelineGroups([a[0],...controls],anchor).map(v=>[v.ref.event,v.ordinals]),[["233731-H1",[4]],["OTHER-SAME-DAY",[1000]]]);
assert.equal(models.opoTimelineCsvFields.length,12);
console.log(JSON.stringify({timeline_checked_providers:58,timeline_checked_exact_groups:selectedCount,max_groups_per_provider:10,original_rows:917,independent_same_date_and_identity_controls:4}));
