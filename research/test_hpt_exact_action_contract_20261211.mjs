// Node contract test; not a browser, layout or release qualification.
import {strict as A} from 'node:assert';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const [source, fixture, base] = process.argv.slice(2);
const {manifest, directory, rows} = JSON.parse(readFileSync(fixture, 'utf8'));
const e = manifest.source.source_sha256, r = directory, all = rows.filter(x => x[2] === '6938');
const good = {state:'AL',case:'6938',ordinal:'9158',edition:e};
const link = '#hpt-enforcement?' + new URLSearchParams(good);
A.equal(all.length, 3);
const found = all.find(x=> x[0]===9158);
A.equal(found[10], '2026-06-23');

class Node {
  constructor(tag){ this.tag=tag; this.children=[]; this.dataset={}; this.attributes={}; this.events={}; this.inner=''; }
  set textContent(value){this.inner=value; this.children=[];}
  get textContent(){return this.inner+this.children.map(n=>n.textContent??String(n)).join('');}
  append(...c){this.children.push(...c);}
  replaceChildren(...c){this.inner='';this.children=c;}
  setAttribute(k,v){this.attributes[k]=v;}
  addEventListener(k,v){this.events[k]=v;}
}
const walk = (node)=>[node,...node.children.filter(x=>x instanceof Node).flatMap(walk)];
async function start(file){
  const body=new Node('main');
  const context=vm.createContext({
    exportsForFixture:null, appFixture:body, manifestFixture:manifest, rowFixture:rows, recordFixture:r,
    Node, document:{getElementById:()=>body,createElement:x=>new Node(x),createTextNode:x=>String(x)},
    window:{addEventListener(){}}, location:{hash:''}, URL, URLSearchParams, AbortController, console,
    encodeURIComponent, Date,
  });
  const src=readFileSync(file,'utf8');
  const i=src.indexOf('window.addEventListener("hashchange"');
  A.ok(i>0, 'expected production entry point');
  vm.runInContext(src.slice(0,i)+String.raw`
    baseline={manifest:{jurisdictions:["AL","NY"]}};
    let reads=0, output;
    hptManifest=async ()=>manifestFixture;
    hptState=async (state)=>{reads++;return rowFixture.filter(x=>x[6]===state)};
    csv=(name,rows)=>{output={name,rows}};
    exportsForFixture={brief:()=>hospitalBriefHptRows(recordFixture,{manifest:manifestFixture,assigned:rowFixture.filter(x=>x[13].some(y=>y[0]===recordFixture.source&&y[1]===recordFixture.state&&y[2]===recordFixture.ccn)&&x[13].length===1),unresolved:[]}), run:hptResearch, parse, io:()=>[reads,output]};
  `,context);
  return {body,api:context.exportsForFixture,loc:context.location};
}
const title='Most recent qualified historical action date';
const B=await start(base);
const prior=B.api.brief().find(x=>x.metric===title);
A.equal(prior.reference,'source_ordinal:9158;case_id:6938');
A.equal(prior.href,'#hpt-enforcement?state=AL&case=6938');
const C=await start(source);
const latest=C.api.brief().find(x=>x.metric===title);
A.equal(latest.href,link);
A.equal(latest.value,'2026-06-23');
A.equal(latest.reference,prior.reference);
const signal=new AbortController().signal;
async function go(path){C.body.replaceChildren();C.loc.hash=path;return C.api.run(C.api.parse().p,signal,0);}
const caseLinks = () => walk(C.body).filter(x=>x.tag==='a'&&x.attributes['aria-label']?.startsWith('Open CMS action row '));
await go(link);
A.deepEqual(caseLinks().map(x=>Number(x.textContent)),[9158]);
A.match(C.body.textContent,/Showing exact published CMS action row 9158/);
const exporter=walk(C.body).find(x=>x.tag==='button'&&x.textContent==='Export matching enforcement actions');
A.ok(exporter);
exporter.events.click();
const [,out]=C.api.io();
A.equal(out.rows.length,2);
A.deepEqual(Array.from(out.rows[1].slice(0,6)),['FS-169',e,manifest.source.publisher_version,9158,found[1],'6938']);
const broaden=walk(C.body).find(x=>x.tag==='a'&&x.textContent==='View all actions for this investigation');
A.equal(broaden.href,prior.href);
await go(broaden.href);
A.deepEqual(caseLinks().map(x=>Number(x.textContent)), all.map(x=>x[0]));
for(const p of [
 link.replace('ordinal=9158','ordinal=5499'),link.replace('case=6938','case=6937'),link.replace('state=AL','state=NY'),
]){
 await go(p);
 A.match(C.body.textContent,/No broader lookup was substituted/);
 A.equal(caseLinks().length,0);
}
const invalid=[
 link.replace('ordinal=9158','ordinal=09158'),link.replace('ordinal=9158','ordinal=0'),link.replace('ordinal=9158','ordinal=13356'),
 link.replace(e,'0'.repeat(64)),link+'&ordinal=9158',link+'&case=6938',link+'&junk=x',
 link.replace('&edition='+e,''),link.replace('&ordinal=9158','')
];
for(const p of invalid){
 const reads=C.api.io()[0];
 await A.rejects(go(p),/No broader lookup was substituted/);
 A.equal(C.api.io()[0],reads,'bad pin must reject before retrieving state shard');
}
console.log(JSON.stringify({reproduced_baseline_case_scope:3,exact_result_rows:1,exact_csv_rows:1,unmatched_triplets:3,malformed_or_stale_links:invalid.length,restored_case_rows:3}));
