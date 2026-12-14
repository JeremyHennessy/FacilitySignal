// Usage: node research/verify_emtala_exact_event_20261212.mjs PUBLIC_WEB_ROOT [product/product.js]
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
const [root, productPath='product/product.js']=process.argv.slice(2);
assert(root,"supply the already-qualified public web root");
const title='cms-qcor-emtala', ed='a7ce02e260fb2b2bcbb5838bb3dff97b34674347e2f1c21840386a82e3cb212b';
const sha=b=>createHash('sha256').update(b).digest('hex');
const pinned=(path,pin,bytes)=>{const b=readFileSync(join(root,title,path));assert.equal(sha(b),pin);if(bytes!==undefined)assert.equal(b.length,bytes);return JSON.parse(b);};
const manifest=pinned('manifest.json','3f031da1b74a89b68b8c234f8833fe80f9010e4ed21cc60d96f2288778757713');
assert.equal(manifest.source.source_sha256,ed);
const js=readFileSync(productPath,'utf8'),core=js.slice(js.indexOf('function emtalaExactQuery('),js.indexOf('async function loadEmtala('));
const date=js.split('\n').find(x=>x.startsWith('function fiscalDate('));
const need=(c,m)=>{if(!c)throw Error(m)};
const route=(v,p)=>'#'+v+'?'+new URLSearchParams(p);
const node=(tag,cls,s)=>({tag,cls,s,children:[],dataset:{},attributes:{},
 append(...a){this.children.push(...a.flat().filter(x=>x!==undefined&&x!==null))},
 replaceChildren(...a){this.children=[];this.append(...a)},
 setAttribute(k,v){this.attributes[k]=String(v)},
 getAttribute(k){return this.attributes[k]??null}
});
const add=(n,...a)=>(n.append(...a),n);
const link=(label,href)=>({tag:'a',label,href});
const button=(label,run)=>({tag:'button',label,run});
const table=(columns,rows)=>({columns,rows});
const src=Function('need','emtalaSource','emtalaFields','emtalaLabels','route','node','add','link','button','controls','table','facts','provenance','sourceLabel','n','csv',
 date+'\n'+core+'\nreturn {emtalaExactQuery,emtalaExactRows,emtalaExactPath,emtalaSourceCsv,renderEmtalaExactEvent}');
let out;
const fields=manifest.source.fields;
const api=src(need,ed,fields,fields,route,node,add,link,button,()=>node('div'),table,rows=>({rows}),link,(v)=>v,String,(name,rows)=>{out={name,rows}});
let providers=0,groups=0,rows=0,fieldsCompared=0,rejections=0,renderCases=0,mobileCases=0;
function verifyMobile(ui,group){
 const list=ui.children.find(t=>t.id==='emtala-exact-event-mobile');
 assert.equal(list?.tag,'ul');
 assert.equal(list.getAttribute('aria-label'),'Exact retained EMTALA finding rows');
 assert.equal(list.children.length,group.length);
 for(let i=0;i<group.length;i++){
  const item=list.children[i],r=group[i],shown=x=>x===null||x===''?'Not reported':String(x);
  assert.equal(item.tag,'li');
  assert.equal(item.children[0].s,'Tag '+shown(r[4]));
  assert.equal(item.children[1].s,shown(r[5]));
  assert.deepEqual(item.children[2].rows,[['Source row',shown(r[0])],['Survey type',shown(r[3])],['Tag type',shown(r[6])],['Row kind',shown(r[7])],['Reported subtype',shown(r[8])]]);
 }
 mobileCases++;
}

const reused=new Map();let sourceOnly=0, ambiguous=0;
for(const [bucket,pin] of Object.entries(manifest.shards)){
 const data=pinned('shards/'+bucket+'.json',pin.sha256,pin.bytes);
 assert.equal(data.bucket,bucket);assert.equal(data.source_sha256,ed);
 assert.equal(Object.keys(data.records).length,pin.provider_keys);
 const state=bucket.split('-')[0];let count=0;
 for(const [ccn,record] of Object.entries(data.records)){
  providers++;const expected=new Map();
  for(const r of record.rows){const key=JSON.stringify([r[1],r[2]]);if(!expected.has(key))expected.set(key,[]);expected.get(key).push(r);count++;}
  for(const group of expected.values()){
   group.sort((a,b)=>a[0]-b[0]);groups++;rows+=group.length;
   const p=new URLSearchParams(api.emtalaExactPath(ccn,state,group[0]).split('?')[1]);
   const q=api.emtalaExactQuery(p);
   assert.deepEqual(q,{ccn,state,event:group[0][1],date:group[0][2],edition:ed});
   assert.deepEqual(api.emtalaExactRows(record,q),group);
   if(q.event==="5BRF11"){
    reused.set(state+"/"+ccn,{q,record,ordinals:group.map(x=>x[0])});
   }
   if((ccn==="021303"&&q.event==="7DUE11")||(ccn==="192010"&&q.event==="4T9B11")){
    const ui=node("section");api.renderEmtalaExactEvent(ui,q,record,manifest);
    assert.equal(ui.dataset.ready,"exact-event");
    verifyMobile(ui,group);
    const controls=ui.children.flatMap(x=>x.children||[]);
    assert(controls.some(x=>x.tag==="button"&&x.label==="Export exact EMTALA event (CSV)"));
    assert(!controls.some(x=>x.tag==="a"&&x.label.startsWith("Open ")));
    if(record.directory_sources.length===0)sourceOnly++;
    else {assert(record.directory_sources.length>1);ambiguous++;}
   }
   const data=api.emtalaSourceCsv(ccn,state,'association',manifest,group);
   for(let i=0;i<group.length;i++){
    assert.deepEqual(data[i+1].slice(0,7),[title,ed,manifest.source.source_capture,ccn,state,'association','yes']);
    assert.deepEqual(data[i+1].slice(7),group[i]);fieldsCompared+=data[i+1].length;
   }
   for(const key of ['ccn','state','event','date','edition']){
    const dup=new URLSearchParams(p);dup.append(key,'XXXXXX');assert.throws(()=>api.emtalaExactQuery(dup));rejections++;
   }
   for(const suspect of [{edition:'0'.repeat(64)},{date:'2026-02-29'},{event:'GARBAGE'},{return:'#facility'}]){
    assert.throws(()=>api.emtalaExactQuery(new URLSearchParams({...q,...suspect})));rejections++;
   }
   assert.deepEqual(api.emtalaExactRows(record,{...q,date:'1900-01-01'}),[]);rejections++;
   if(ccn==='050390'&&q.event==='YUE411'){
    assert.deepEqual(group.map(r=>r[0]),[1242,1243,1244,1245,1246]);
    const ui=node('section');api.renderEmtalaExactEvent(ui,q,record,manifest);
    assert.equal(ui.dataset.ready,'exact-event');
    verifyMobile(ui,group);
    const exportBtn=ui.children.flatMap(c=>c.children||[]).find(x=>x.tag==='button');exportBtn.run();
    assert.equal(out.rows.length,6);assert.equal(out.name,'facilitysignal-emtala-event-CA-050390-YUE411-2025-05-30.csv');
    assert.equal(ui.children.find(t=>t.id==='emtala-exact-event-findings').rows.length,5);
    api.renderEmtalaExactEvent(ui,{...q,date:'1900-01-01'},record,manifest);
    assert.equal(ui.dataset.ready,'missing-event');
    assert(!ui.children.some(n=>n.tag==='button'||n.children?.some(c=>c.tag==='button')));renderCases+=2;
   }
  }
 }
 assert.equal(count,pin.rows);
}
assert.equal(rows,11772);assert.equal(groups,4822);assert.equal(providers,2665);
assert.equal(renderCases,2);assert.equal(mobileCases,3);
assert.equal(sourceOnly,1);assert.equal(ambiguous,1);
const ca=reused.get("CA/050492"),ne=reused.get("NE/280032");
assert.deepEqual(ca.ordinals,[1352,1353]);assert.deepEqual(ne.ordinals,[6492,6493,6494,6495]);
assert.deepEqual(api.emtalaExactRows(ca.record,{...ca.q,date:ne.q.date}),[]);
assert.deepEqual(api.emtalaExactRows(ne.record,{...ne.q,date:ca.q.date}),[]);rejections+=2;

assert.equal(api.emtalaExactQuery(new URLSearchParams('state=CA&ccn=050390')),null);
console.log(JSON.stringify({providers,groups,rows,fieldsCompared,rejections,renderCases,mobileCases,sourceOnly,ambiguous}));
