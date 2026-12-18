import fs from 'node:fs';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
const base=process.argv[2];
assert.ok(base,'Supply sealed FacilitySignal runtime root');
const J='product/product.js', root='web/cms-qcor-clia';
const read=p=>fs.readFileSync(base+'/'+p);
const code=read(J), hash=b=>crypto.createHash('sha256').update(b).digest('hex');
assert.equal(hash(code),'745cee43a80dcac9c2bb3a4e6bbb3ca0f3e8026bb07423e489219794e21e72cd');
const m=JSON.parse(read(root+'/manifest.json')), shard=read(root+'/shards/LA.json');
assert.equal(hash(shard),m.shards.LA.sha256);
const rows=JSON.parse(shard).rows;
const ref={state:'LA',clia:'19D0461975',event:'6P0Y11',date:'2024-10-11',edition:m.source.source_sha256};
const group=rows.filter(x=>x[1]===ref.clia&&x[2]===ref.event&&x[3]===ref.date&&x[6]===ref.state&&x[7]==='qualified_postal_code');
const tags=new Set(group.filter(x=>x[5]==='nonmemo_tag').map(x=>x[4]).filter(Boolean));
const expect=rows.filter(x=>x[1]===ref.clia&&x[3]<ref.date&&x[6]===ref.state&&x[7]==='qualified_postal_code'&&x[5]==='nonmemo_tag'&&tags.has(x[4]))
 .sort((a,b)=>b[3].localeCompare(a[3])||a[0]-b[0]);
assert.equal(expect.length,51);
let blob=null, downloaded=null, focused=null;
function fake(tagName){
 return {tagName,isConnected:true,open:false,attrs:{},kids:[],textContent:'',className:'',append(...kids){this.kids.push(...kids)},setAttribute(k,v){this.attrs[k]=v},
 addEventListener(k,f){this[k+'Handler']=f},click(){downloaded=this.download},remove(){this.removed=true},focus(){focused=this}};
}
const doc={getElementById:()=>null,createElement:fake,body:fake('body')};
const urls={createObjectURL(b){blob=b;return 'blob:sealed-test'},revokeObjectURL(){}};
const history={state:{other:'preserved'},replaceState(state,title){assert.equal(title,'');this.state=state}};
const location={hash:'#clia-regulatory?state=LA'};
const hooks=new Function('document','URL','setTimeout','history','location',code.toString().split('window.addEventListener("hashchange"')[0]+';return {cliaEarlierTagPanel,cliaExactRouteRef,cliaExactObservation,cliaExactObservationPanel};')(doc,urls,()=>{},history,location);
const panel=hooks.cliaEarlierTagPanel(m,ref,group,rows);
function all(n,tag){if(n.removed)return [];return [ ...(n.tagName===tag?[n]:[]),...n.kids.flatMap(x=>all(x,tag))];}
assert.equal(all(panel,'summary')[0].textContent,'Open earlier matching observations');
assert.equal(all(panel,'a').length,12);
const more=all(panel,'button').find(x=>x.textContent==='Show older matching observations');
const status=all(panel,'p').find(x=>x.attrs.role==='status');
all(panel,'details')[0].open=true;
let prior=12;
for(const count of [24,36,48,51]){
 more.clickHandler();
 const shown=all(panel,'a');
 assert.equal(shown.length,count);
 assert.equal(focused,shown[prior]);
 assert.equal(status.textContent,'Showing '+count+' of 51 matching observations.');
 prior=count;
}
const links=all(panel,'a');
assert.equal(all(panel,'button').length,1); 
for(const [i,a] of links.entries()){
 const r=expect[i], [route,q]=a.href.split('?');
 assert.equal(route,'#clia-regulatory');
 assert.deepEqual(Object.fromEntries(new URLSearchParams(q)),{...ref,event:r[2],date:r[3],source_row:String(r[0])});
 const entered=hooks.cliaExactRouteRef(new URLSearchParams(q));
 assert.equal(hooks.cliaExactObservation(rows,entered.group,entered.ordinal),r);
}
const button=all(panel,'button')[0];assert.equal(button.textContent,'Export earlier matching CLIA tags');
button.clickHandler();
assert.equal(downloaded,'facilitysignal-clia-earlier-matching-tags.csv');
const csv=await blob.text();
const quote=v=>'"'+String(v??'').replace(/^(\s*[=+@-])/,"'$1").replace(/"/g,'""')+'"';
const header=['source_id','source_sha256','source_capture','anchor_survey_event','anchor_survey_date',...m.source.fields];
const trips=expect.map(r=>[m.source.source_id,ref.edition,m.source.source_capture,ref.event,ref.date,...r]);
assert.equal(csv,[header,...trips].map(xs=>xs.map(quote).join(',')).join('\r\n')+'\r\n');
console.log('PASS: exact candidate built all 51 source links in five batches and serialized all 51 source rows, with identical order and provenance');

links.at(-1).clickHandler({button:0,ctrlKey:true});
assert.equal(history.state.facilitySignalCliaEarlierTags.ordinal,null);
links.at(-1).clickHandler({button:0});
assert.equal(history.state.other,'preserved');
assert.equal(history.state.facilitySignalCliaEarlierTags.ordinal,expect.at(-1)[0]);
const scoped=structuredClone(history.state);
for(const mutate of [state=>state.facilitySignalCliaEarlierTags.scope+='!',state=>state.facilitySignalCliaEarlierTags.shown=1001,state=>state.facilitySignalCliaEarlierTags.shown=13]){
 history.state=structuredClone(scoped);mutate(history.state);focused=null;
 const wrong=hooks.cliaEarlierTagPanel(m,ref,group,rows);await Promise.resolve();
 assert.equal(all(wrong,'a').length,12);assert.equal(all(wrong,'details')[0].open,false);assert.equal(focused,null);
}
history.state=structuredClone(scoped);
const restored=hooks.cliaEarlierTagPanel(m,ref,group,rows);await Promise.resolve();
assert.equal(all(restored,'details')[0].open,true);
assert.equal(all(restored,'a').length,51);
assert.equal(focused,all(restored,'a').at(-1));
focused=null;
const detached=hooks.cliaEarlierTagPanel(m,ref,group,rows);detached.isConnected=false;await Promise.resolve();
assert.equal(focused,null);
const failWrite=history.replaceState;history.replaceState=()=>{throw Error('history unavailable')};
assert.doesNotThrow(()=>all(restored,'a').at(-1).clickHandler({button:0}));
history.replaceState=failWrite;
all(restored,'details')[0].open=false;all(restored,'details')[0].toggleHandler();
assert.equal(history.state.facilitySignalCliaEarlierTags.open,false);
const closed=hooks.cliaEarlierTagPanel(m,ref,group,rows);
assert.equal(all(closed,'a').length,51);assert.equal(all(closed,'details')[0].open,false);
console.log('PASS: exact history restores disclosure, count, and focused source; invalid scope, count, detached DOM, modifier click, failed history writes and unrelated state tested');

const last=expect.at(-1), url=new URLSearchParams(links.at(-1).href.split('?')[1]);
assert.equal(hooks.cliaExactRouteRef(new URLSearchParams(ref)).ordinal,null);
assert.equal(hooks.cliaExactRouteRef(new URLSearchParams({state:'LA',q:'65267'})).group,undefined);
for(const bad of [p=>p.append('source_row',String(last[0])),p=>p.delete('event'),p=>p.append('event',last[2]),p=>p.set('edition','wrong'),
  ...['0','1','018','187645','-2','1e4','65267.0',' 65267'].map(bad=>p=>p.set('source_row',bad))]){
 const p=new URLSearchParams(url);bad(p);assert.equal(hooks.cliaExactRouteRef(p),null);
}
const valid=hooks.cliaExactRouteRef(url), anchorOrdinal=group[0][0];
assert.equal(hooks.cliaExactObservation(rows,valid.group,anchorOrdinal),null);
assert.equal(hooks.cliaExactObservation(rows,{...valid.group,state:'MO'},valid.ordinal),null);
assert.equal(hooks.cliaExactObservation([...rows,last],valid.group,valid.ordinal),null);
const proof=hooks.cliaExactObservationPanel(last);
const result=all(proof,'dd').map(x=>x.textContent);
assert.deepEqual(result.slice(0,2),[String(last[0]),last[4]]);
assert.deepEqual(result.slice(3),[last[3],last[2],last[1]]);
assert.deepEqual([last[0],last[4],last[2]],[65267,'D6054','EFXF11']);
console.log('PASS: source row is bound to a unique survey and edition; no broad substitute or duplicate accepted.');
