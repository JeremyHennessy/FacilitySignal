import fs from 'node:fs';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const [js,hospital,nursing]=process.argv.slice(2);
const code=fs.readFileSync(js,'utf8');new Function(code);
const between=(a,b)=>{const i=code.indexOf(a),j=code.indexOf(b,i+a.length);assert(i>=0&&j>i);return code.slice(i,j)};
const sameLine=a=>between(a,'\n');
let checks=0;
const equal=(a,b)=>{assert.deepEqual(a,b);checks++};
const must=(g)=>{assert.ok(g);checks++};
const bad=(f,re)=>{assert.throws(f,re);checks++};
const files={hospital:[hospital,'48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5',3561],
 nursing:[nursing,'fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f',13408]};
const packs={},dload=[],panels=[],regions=new Set(),render=[];
for(const [source,[path,sha,count]] of Object.entries(files)){
 const raw=fs.readFileSync(path);equal(createHash('sha256').update(raw).digest('hex'),sha);
 const {records}=JSON.parse(raw);equal(records.length,count);
 const reports=new Map(),ps=new Map();
 for(const x of records){
  const k=x.state+':'+x.ccn;regions.add(x.state);
  if(!reports.has(k))reports.set(k,[]);
  reports.get(k).push(x);ps.set(k,{state:x.state,ccn:x.ccn,source});
 }
 packs[source]={records,reports,providers:[...ps.values()]};
}
const location=new URL('https://jeremyhennessy.github.io/FacilitySignal/product/?utm_source=chatgpt#historical-reports?source=hospital');
const cfg={URL,URLSearchParams,location,baseline:{manifest:{jurisdictions:[...regions]}},
 need:(x,m)=>assert(x,m),snfPublic:()=>true,serial:1,key:r=>r.source+':'+r.state+':'+r.ccn,
 historicalReports:async s=>(dload.push('reports:'+s),packs[s].reports),directory:async s=>(dload.push('directory:'+s),packs[s].providers),
 app:{append:(...x)=>render.push(...x)},sourceLabel:s=>s,node:(...a)=>({kind:a[0],a,append(){},setAttribute(){},select(){}}),
 pagehead:(...x)=>x,panel:(...x)=>(panels.push(x),x),button:(...a)=>a,controls:()=>[],add:(...a)=>a,link:(...a)=>a,
 namedTable:(...a)=>a,providerLink:r=>r.ccn,reportLink:(r,x)=>x.report_key,historicalFieldLabels:{available_beds_at_period_end:'beds',available_bed_days:'days'},historicalValue:v=>v,
 addHospitalAmountPanel:async (app,items)=>dload.push(['hospital-native',items.map(x=>x.report.report_key)]),
 addNursingStatement:async (app,items)=>dload.push(['nursing-native',items.map(x=>x.report.report_key)]),
 publicFiscalRegulatoryPanel:async (items,source)=>{checks++;assert(items.every(({provider:r})=>r.source===source))},localStorage:{getItem(){throw Error('Must not read saved portfolio')},setItem(){throw Error('Must not alter saved portfolio')}}
};
const snippets=[
 ...["const historicalPins=","const hospitalFiscalPin=","const hospitalDetailPin=","const nursingStatementPin=","const evidenceKey=","function route(view"].map(sameLine),
 between('function reportRows(','function parameters('),
 between('function nursingSharedPeriod(','async function addNursingStatement('),
 between('function publicFiscalEdition(','async function historicalResearch(')
];
const methods=new Function(...Object.keys(cfg),snippets.join('\n')+'\nreturn {publicFiscalSelection,publicFiscalItems,publicFiscalLink,publicFiscalEvidence,publicFiscalShareButton};')(...Object.values(cfg));
function fromHash(h){return new URLSearchParams(h.split('?')[1]);}
const plans=[];
for(const [source,{reports,providers,records}] of Object.entries(packs)){
 const byPeriod=new Map(),seen=new Set();
 for(const r of records){
  const period=r.period_begin+'/'+r.period_end,pk=r.state+':'+r.ccn;
  const k=pk+'/'+period;must(!seen.has(k));seen.add(k);
  if(!byPeriod.has(period))byPeriod.set(period,[]);
  byPeriod.get(period).push({provider:{source,ccn:r.ccn,state:r.state},report:r});
 }
 let tested=0,lead=0;let first=null;
 for(const items of byPeriod.values()){
  if(items.length<2)continue;const selected=items.slice(0,4);
  const query=fromHash(methods.publicFiscalLink(selected,source));first??=query;
  const out=methods.publicFiscalItems(methods.publicFiscalSelection(query),reports,providers);
  equal(out.map(t=>t.report.report_key),selected.map(t=>t.report.report_key));
  equal(out.map(t=>t.provider.ccn),selected.map(t=>t.provider.ccn));
  lead+=selected.filter(({provider:r})=>r.ccn.startsWith('0')).length;
  tested++;
 }
 must(tested>0&&lead>0);
 const to=key=>new URLSearchParams(first.toString()), a=first.get('reports').split('|'), selected=methods.publicFiscalSelection(first);
 const m=(k,value)=>{const u=to();u.set(k,value);return u};
 for(const k of ['source','edition','reports']){
   const dup=to();dup.append(k,dup.get(k));bad(()=>methods.publicFiscalSelection(dup),/Invalid exact fiscal comparison link/);
 }
 const hidden=to();hidden.append('private', '1');bad(()=>methods.publicFiscalSelection(hidden),/Invalid exact fiscal comparison link/);
 bad(()=>methods.publicFiscalSelection(m('edition','older')),/No substitute edition/);
 bad(()=>methods.publicFiscalSelection(m('reports',a[0]+'|'+a[0])),/distinct exact provider reports/);
 bad(()=>methods.publicFiscalSelection(m('reports',a[0])),/distinct exact provider reports/);
 bad(()=>methods.publicFiscalSelection(m('reports',a[0]+'|'+a[1].split(':').slice(0,2).join(':')+':'+a[0].split(':').at(-1))),/distinct exact provider reports/);
 bad(()=>methods.publicFiscalItems({...selected,refs:[{...selected.refs[0],id:'99999999999999999999'},...selected.refs.slice(1)]},reports,providers),/No substitute selected/);
 bad(()=>methods.publicFiscalItems({...selected,refs:[{...selected.refs[0],state:'ZZ'},...selected.refs.slice(1)]},reports,providers),/No substitute selected/);
 const exact=methods.publicFiscalItems(selected,reports,providers);
 const alt=records.find(r=>r.ccn!==exact[0].report.ccn&&r.period_end!==exact[0].report.period_end);
 must(alt);const other={state:alt.state,ccn:alt.ccn,id:alt.report_key};
 bad(()=>methods.publicFiscalItems({source,refs:[selected.refs[0],other]},reports,providers),/Different fiscal periods/);
 const h=methods.publicFiscalLink(exact,source);await methods.publicFiscalEvidence(new AbortController().signal,1,h);
 equal(dload.at(-1),[source+'-native',exact.map(x=>x.report.report_key)]);must(render.some(x=>x[1]==='Public fiscal comparison'));
 const ctrl=panels.at(-1);
 equal(ctrl[0],'Share this comparison');must(ctrl[1].a[2]==='Exact public comparison link');
 const previous=render.length;const abort=new AbortController();abort.abort();await methods.publicFiscalEvidence(abort.signal,1,h);equal(render.length,previous);
 plans.push([source,records.length,tested,lead,exact.map(x=>x.report.report_key)]);
}
const az=packs.hospital.records.filter(r=>['817798','817892'].includes(r.report_key));
equal(az.length,2);equal(az.map(x=>x.period_begin+'/'+x.period_end),Array(2).fill('2024-04-01/2025-03-31'));
const ar=az.map(report=>({provider:{source:'hospital',state:report.state,ccn:report.ccn},report}));
const b=methods.publicFiscalShareButton(()=>ar,'hospital');
must(b.disabled);b[1]();must(location.hash.startsWith('#fiscal-evidence?'));const replay=methods.publicFiscalItems(methods.publicFiscalSelection(fromHash(location.hash)),packs.hospital.reports,packs.hospital.providers);
equal(replay.map(x=>x.report.report_key),az.map(x=>x.report_key));
console.log(JSON.stringify({checks,plans,liveArizonaModel:replay.map(x=>[x.report.report_key,x.provider.ccn])}));
