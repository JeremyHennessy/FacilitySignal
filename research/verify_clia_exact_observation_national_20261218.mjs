import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
const [source,root]=process.argv.slice(2);
assert.ok(source && root, 'usage: node verifier.mjs product/product.js <directory containing verified CLIA manifest and shards>');
const sha=data=>createHash('sha256').update(data).digest('hex');
const program=readFileSync(source,'utf8');
const start=program.indexOf('const cliaSurveyRoot='),end=program.indexOf('function cliaSurveyUnavailable',start);
const fn=name=>program.split('\n').find(x=>x.startsWith('function '+name+'('));
assert.ok(start>=0&&end>start&&fn('route')&&fn('fiscalDate'));
const manifestBytes=readFileSync(root+'/manifest.json');
const m=JSON.parse(manifestBytes);
let downloaded,focused;
class E{
 constructor(t,s){this.tag=t;this.text=s;this.children=[];this.attributes={};this.listeners={};this.isConnected=true;}
 append(...xs){for(const x of xs){x.parent=this;this.children.push(x);}}
 setAttribute(k,v){this.attributes[k]=v;}
 addEventListener(k,v){this.listeners[k]=v;}
 remove(){this.parent.children=this.parent.children.filter(x=>x!==this);}
 focus(){focused=this;}
 find(fn){return this.all(fn)[0];}
 all(fn){return [...(fn(this)?[this]:[]),...this.children.flatMap(x=>x.all(fn))];}
}
const loc={}, history={replaceState(v){this.state=v;}}, queues=[];
const node=(t,_c,s)=>new E(t,s);
const add=(t,...xs)=>(t.append(...xs),t);
const census={jurisdictions:0,rows:0,groups:0,eligible_groups:0,large_groups:0,reveal_actions:0,generated_links:0,unique_observations:0,cross_event_refusals:0};
const sandbox={URLSearchParams,location:loc,history,node,add,n:x=>String(x),facts:rows=>{const e=new E('facts');e.facts=rows;return e;},
 button:(s,click)=>Object.assign(new E('button',s),{click}),link:(s,href)=>Object.assign(new E('a',s),{href}),
 queueMicrotask:fn=>queues.push(fn),csv:(name,rows)=>{downloaded={name,rows};}};
const a=runInNewContext(fn('route')+'\n'+fn('fiscalDate')+'\n'+program.slice(start,end)+
 '\n({route,cliaSurveyPin,cliaSurveySource,cliaExactRouteRef,cliaExactObservation,cliaExactObservationPanel,cliaEarlierTagPanel})',sandbox);
assert.equal(sha(manifestBytes),a.cliaSurveyPin); assert.equal(m.source.source_sha256,a.cliaSurveySource);
const params=link=>new URLSearchParams(link.slice(link.indexOf('?')+1));
const unique=new Set();
const enc=(rows)=>JSON.stringify(rows);
const expectedHeader=['source_id','source_sha256','source_capture','anchor_survey_event','anchor_survey_date',...m.source.fields];
for(const [state,pin] of Object.entries(m.shards)){
 const bytes=readFileSync(root+'/shards/'+state+'.json');
 assert.equal(sha(bytes),pin.sha256);assert.equal(bytes.length,pin.bytes);
 const {rows,state:retainedState,source_sha256:edition}=JSON.parse(bytes);
 assert.equal(retainedState,state);assert.equal(edition,a.cliaSurveySource);assert.equal(rows.length,pin.rows);
 census.jurisdictions++;census.rows+=rows.length;
 const groups=new Map(),labTags=new Map();
 for (const x of rows){
  const k=x.slice(1,4).join('|');
  if(!groups.has(k))groups.set(k,[]);
  groups.get(k).push(x);
  if(x[5]==='nonmemo_tag'){
   const ik=x[1]+'|'+x[4];
   if(!labTags.has(ik))labTags.set(ik,[]);
   labTags.get(ik).push(x);
  }
 }
 census.groups+=groups.size;
 const anchorsPerLab=new Map();
 for(const anchorRows of groups.values()){
  const [_,clia,event,date]=anchorRows[0];
  const tags=new Set(anchorRows.filter(r=>r[5]==='nonmemo_tag').map(r=>r[4]));
  const wanted=[...tags].flatMap(tag=>(labTags.get(clia+'|'+tag)||[]).filter(r=>r[3]<date))
    .sort((x,y)=>x[3]===y[3]?x[0]-y[0]:x[3]>y[3]?-1:1);
  if(!wanted.length)continue;
  const anchor={state,clia,event,date,edition};
  loc.hash=a.route('clia-regulatory',anchor);history.state={keep:'marker'};downloaded=null;
  const e=a.cliaEarlierTagPanel(m,anchor,anchorRows,rows);
  const more=()=>e.find(t=>t.tag==='button'&&t.text==='Show older matching observations');
  const links=()=>e.all(t=>t.tag==='a');
  const disclosure=e.find(t=>t.tag==='details');
  census.eligible_groups++;
  assert.equal(links().length,Math.min(wanted.length,12));
  if(wanted.length>12)census.large_groups++;
  while(more()){more().click();census.reveal_actions++;}
  assert.equal(links().length,wanted.length);
  e.find(t=>t.tag==='button'&&t.text==='Export earlier matching CLIA tags').click();
  assert.equal(downloaded.name,'facilitysignal-clia-earlier-matching-tags.csv');
  assert.equal(enc(downloaded.rows),enc([expectedHeader,...wanted.map(x=>[m.source.source_id,edition,m.source.source_capture,event,date,...x])]));
  for(const [i,link] of links().entries()){
   const x=wanted[i], key=params(link.href), actual=a.cliaExactRouteRef(key);
   assert.equal(key.size,6);assert.equal(actual.ordinal,x[0]);assert.equal(actual.group.state,state);
   assert.equal(actual.group.clia,x[1]);assert.equal(actual.group.event,x[2]);assert.equal(actual.group.date,x[3]);
   assert.equal(actual.group.edition,edition); assert.ok(link.attributes['aria-label'].includes('source row '+x[0]));
   const correctGroup=groups.get(x.slice(1,4).join('|'));
   assert.equal(a.cliaExactObservation(correctGroup,actual.group,actual.ordinal),x);
   const card=a.cliaExactObservationPanel(x);
   assert.equal(enc(card.find(t=>t.facts).facts.slice(0,2)),enc([['Source row',x[0]],['Reported tag',x[4]]]));
   key.set('source_row',anchorRows[0][0]);const wrong=a.cliaExactRouteRef(key);
   assert.ok(wrong); assert.equal(a.cliaExactObservation(correctGroup,wrong.group,wrong.ordinal),null);
   assert.equal(a.cliaExactObservation(anchorRows,wrong.group,wrong.ordinal),null);
   census.cross_event_refusals++;
   census.generated_links++;unique.add(x[0]);
  }
  // Per-entry state: restoring this exact history entry selects the final observation without changing its URL.
  if(wanted.length>12){
   disclosure.open=true;disclosure.listeners.toggle();
   const last=links().at(-1);last.listeners.click({button:0});
   assert.equal(history.state.keep,'marker');assert.equal(history.state.facilitySignalCliaEarlierTags.ordinal,wanted.at(-1)[0]);
   focused=null;
   const restored=a.cliaEarlierTagPanel(m,anchor,anchorRows,rows);
   queues.splice(0).forEach(f=>f());
   assert.equal(focused.href,last.href);assert.equal(restored.all(t=>t.tag==='a').length,wanted.length);
  }
 }
}
census.unique_observations=unique.size;
assert.equal(census.jurisdictions,56);assert.equal(census.rows,187643);assert.equal(census.groups,82873);
assert.equal(census.eligible_groups,6239);assert.equal(census.large_groups,165);
assert.equal(census.cross_event_refusals,census.generated_links);
console.log(JSON.stringify(census,null,2));
