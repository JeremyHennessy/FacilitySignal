import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {resolve} from 'node:path';

const root=resolve(process.argv[2]??'.');
const read=path=>readFileSync(resolve(root,path));
const js=read('product/product.js').toString('utf8'),html=read('product/index.html').toString('utf8');
const digest=x=>createHash('sha256').update(x).digest('hex');
assert.deepEqual([...html.matchAll(/"product\.js\?v=([^"]+)"/g)].map(m=>m[1]),[digest(js).slice(0,16)]);
const payloads=Object.fromEntries(['public-directory/dialysis.json','dialysis-service-evidence.json','dialysis-home-pd-evidence.json'].map(n=>[n,read('web/'+n)]));
const entries=JSON.parse(payloads['public-directory/dialysis.json']);
const source=JSON.parse(payloads['dialysis-service-evidence.json']);
const pd=JSON.parse(payloads['dialysis-home-pd-evidence.json']);
const d=js.match(/^\s*dialysis:(\[[^\n]+\]),$/m);
assert(d);
const directory=entries.records.map(row=>({...row,release:entries.release,source:'dialysis'}));
const fields=['dlys_stn_cnt','hmdlys_srvc_sw','prtnl_dlys_srvc_sw','home_trng_sprt_only_srvc_sw','sp_home_trng_sprt_pd_sw'];
const payloadHash=Object.fromEntries(Object.entries(payloads).map(([n,b])=>[n,digest(b)]));
const scope=js.split('const dialysisPin=')[1].split('async function dialysisResearch')[0];
assert(scope&&scope.includes('dialysisDossierEvidenceRows'));
const accum={providers:0,fieldRows:0,linked:0,unlinked:0,pdUnavailable:0,identityRefusals:0,cardActions:0};
let disabled='',downloads=[];
const need=(x,m)=>{if(!x)throw Error(m)};
const exactObjectKeys=(v,k)=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===k.length&&k.every(x=>Object.hasOwn(v,x));
const exact=async(n,hash)=>{assert(payloads[n]);assert.equal(payloadHash[n],hash);if(n===disabled)throw Error('unavailable');return JSON.parse(payloads[n]);};
const elem=(tag,text='',children=[])=>({tag,text,children,append(...kids){this.children.push(...kids)},replaceChildren(...kids){this.children=kids}});
const args={sourcePins:{dialysis:JSON.parse(d[1])},directory:async()=>directory,exact,need,exactObjectKeys,n:String,serial:11,
 panel:(text,...children)=>elem('section',text,children),node:(tag,_,text)=>elem(tag,text),facts:x=>elem('facts',JSON.stringify(x)),add:(el,...kids)=>{el.append(...kids);return el},controls:()=>elem('controls'),
 button:(text,click)=>({...elem('button',text),click}),link:(text,href)=>({...elem('a',text),href}),route:(view,p)=>'#'+view+'?'+new URLSearchParams(p),
 csv:(name,rows)=>downloads.push({name,rows})};
const api=new Function(...Object.keys(args),'const dialysisPin='+scope+'\nreturn {dialysisServices,dialysisDossierEvidenceRows,appendDialysisEvidence};')(...Object.values(args));
const sign={aborted:false};
const data=await api.dialysisServices(sign);
assert.equal(data.rows.length,7471);assert.equal(data.by.size,2194);assert.equal(data.pd.size,2194);
const statusGroups={};
function check(r,rows,pdFailed=false) {
 const [{length:columns},...observations]=rows;
 assert.equal(columns,14);
 assert.deepEqual(observations.map(o=>o[11]),fields);
 assert.equal(observations.length,5);
 for(let i=0;i<observations.length;i++){
  const x=observations[i],f=fields[i],k=r.ccn,last=i===4;
  assert.deepEqual(x.slice(0,10),[r.source,r.state,r.ccn,r.name,r.release,payloadHash['public-directory/dialysis.json'],'CMS iQIES Provider of Services',source.period,source.source_sha256,source.dictionary_sha256]);
  assert.equal(x[10],last?(pdFailed?'':payloadHash['dialysis-home-pd-evidence.json']):payloadHash['dialysis-service-evidence.json']);
  const expected=last&&pdFailed?'unavailable':!Object.hasOwn(source.records,k)?'unlinked':last?pd.records[k]:source.records[k][f].state;
  const value=expected==='reported_count'?source.records[k][f].count:expected==='reported_yes'?'yes':expected==='reported_no'?'no':'';
  assert.deepEqual(x.slice(11),[f,expected,value]);
  statusGroups[expected]=(statusGroups[expected]??0)+1;
 }
}
for(const r of directory){
 const rows=api.dialysisDossierEvidenceRows(data,r);
 check(r,rows);
 accum.providers++;accum.fieldRows+=5;
 if(Object.hasOwn(source.records,r.ccn))accum.linked++;else accum.unlinked++;
}
const record=directory.find(r=>r.ccn==='012306');
const unavailable=directory.find(r=>r.ccn==='052524');
const unlinked=directory.find(r=>!Object.hasOwn(source.records,r.ccn));
for(const bad of [{...record,state:'ZZ'},{...record,source:'nursing'},{...record,ccn:'000000'},{...record,release:'other'}]){
 assert.throws(()=>api.dialysisDossierEvidenceRows(data,bad),/Exact dialysis provider identity not verified/);
 accum.identityRefusals++;
}
const walk=(tree,k)=>[...(tree.tag===k?[tree]:[]),...tree.children.flatMap(x=>walk(x,k))];
for(const r of [record,unavailable,unlinked]){
 const grid=elem('grid');
 await api.appendDialysisEvidence(grid,r,sign,11);
 const [btn]=walk(grid,'button');assert.equal(btn.text,'Download exact iQIES evidence');btn.click();
 const result=downloads.pop();assert.equal(result.name,'facilitysignal-dialysis-iqies-'+r.state+'-'+r.ccn+'.csv');check(r,result.rows);
 assert.equal(walk(grid,'a')[0].href,'#dialysis-services?state='+r.state);
 accum.cardActions++;
}
disabled='dialysis-home-pd-evidence.json';
const pdGap=await api.dialysisServices(sign);assert.equal(pdGap.pd,null);
for(const r of [record,unavailable,unlinked]){check(r,api.dialysisDossierEvidenceRows(pdGap,r),true);accum.pdUnavailable++;}
let grid=elem('grid');await api.appendDialysisEvidence(grid,record,sign,11);walk(grid,'button')[0].click();check(record,downloads.pop().rows,true);accum.cardActions++;
disabled='dialysis-service-evidence.json';
grid=elem('grid');await api.appendDialysisEvidence(grid,record,sign,11);
assert.equal(walk(grid,'button').length,0);
assert(walk(grid,'p').some(x=>x.text.includes('no service value inferred')));
assert.equal(accum.linked,2194);assert.equal(accum.unlinked,5277);assert.equal(accum.fieldRows,37355);
console.log(JSON.stringify({scope:'pinned full-directory helper and DOM-stub card; not rendered-browser QA',...accum,statusGroups}));
