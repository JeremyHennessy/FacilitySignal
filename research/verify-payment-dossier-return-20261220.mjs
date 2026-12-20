import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {patchPaymentEvidenceLinks} from './payment-evidence-exact-link-candidate-20261220.mjs';
import {patchPaymentDossierReturn} from './payment-dossier-return-candidate-20261220.mjs';
const [filename,root]=process.argv.slice(2), data={}, hash={}, read=(path,expected)=>{
 const bytes=fs.readFileSync(root+'/'+path), got=createHash('sha256').update(bytes).digest('hex');
 if(got!==expected)throw Error('Unpinned '+path);
 hash[path]=got;return data[path]=JSON.parse(bytes);
};
const orig=fs.readFileSync(filename,'utf8');
if(createHash('sha256').update(orig).digest('hex')!=='2c446efd05f13f4fb0b66effa128c4ecce708640d31909054f733aa45d7bf15e')throw Error('Wrong app baseline');
const m=read('cms-hospital-payment/manifest.json','a3f2fb6f552f007a154b8e60dfeefa8541aec87db1b33a7c6279d4b2bd5344bc');
const shards=Object.keys(m.shards).filter(x=>x.endsWith('-matched-IL'));
for(const key of [...shards,'payment-mspb-state-all','payment-mspb-national-all','payment-hac-unmatched-IL']){
 const path='cms-hospital-payment/shards/'+key+'.json';read(path,m.shards[key].sha256);
}
const manifest=read('public-directory/manifest.json','fa392edb9108636fd4c2293147c7832fc5734759a6524bc2cdb321c8958c343b');
const directory=read('public-directory/hospital.json','222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a').records.map(x=>({...x,source:'hospital'}));
const by=new Map(directory.map(x=>[x.state+':'+x.ccn,x]));
const patched=patchPaymentDossierReturn(patchPaymentEvidenceLinks(orig));
new Function(patched);
const decode=x=>Object.fromEntries(new URLSearchParams(x.slice(x.indexOf('?')+1)));
const elems=(v,tag)=>Array.isArray(v)?v.flatMap(w=>elems(w,tag)):!v||typeof v!=='object'?[]:[...(v.tag===tag?[v]:[]),...elems(v.children??v.r??[],tag)];
let checks=0, rows=0, panels=0;
function eq(a,b){if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify([a,b]).slice(0,330));checks++}
function setup(script){
 const pos=script.indexOf('function route(view'), route=script.slice(pos,script.indexOf('\n',pos)),code=script.slice(script.indexOf('const paymentPin='),script.indexOf('/* Current PCHQR'));
 const node=(tag,cls,value)=>({tag,cls,value,dataset:{},children:[],append(...v){this.children.push(...v)},addEventListener(type,fn){this[type]=fn},replaceChildren(...v){this.children=v},scrollIntoView(){}});
 const add=(a,...v)=>{a.append(...v);return a},app=node('main'),out=[],calls=[];
 const location={origin:'https://jeremyhennessy.github.io',pathname:'/FacilitySignal/product/',search:'?utm_source=source-check',hash:''};
 const ctx={app,location,URLSearchParams,URL,node,add,need:(x,e)=>{if(!x)throw Error(e)},baseline:{manifest},serial:1,
 exact:async(path,h)=>{if(!data[path]||h!==hash[path])throw Error('wrong fixture '+path);calls.push(path);return data[path]},
 panel:(title,...v)=>add(node('section','panel',title),...v),pagehead:(...x)=>x,facts:x=>x,table:(h,r)=>({tag:'table',h,r}),
 button:(value,fn)=>({tag:'button',value,fn}),link:(value,href)=>({tag:'a',value,href}),controls:()=>node('controls'),n:String,field:(text,name,value)=>{const c=node('input',null,value);return {tag:'label',name,querySelector:()=>c}},
 stateOpts:()=>[],csv:(name,rows)=>out.push({name,rows}),footnoteMeaning:()=>'',generalValue:x=>x,clinicalFootnotes:async()=>new Map(),providerLink:r=>({tag:'provider',state:r.state,ccn:r.ccn}),directory:async()=>directory};
 const expose=['appendHospitalPayment','hospitalPaymentResearch','paymentKey',...(script.includes('function paymentDossierHref(')?['paymentDossierHref','paymentDossierKind','paymentExactHref']:[])];
 return {...new Function(...Object.keys(ctx),route+'\n'+code+';return {'+expose+'}')(...Object.values(ctx)),out,app,calls};
}
const decoded=key=>{const s=data['cms-hospital-payment/shards/'+key+'.json'];return {k:s.dataset,rows:s.rows.map(([o,...v])=>[o,v.map(i=>s.dictionary[i]),s.group])}};
const namespace=setup(patched);
for(const shard of shards){
 const {k,rows:a}=decoded(shard);if(!a.length)continue;
 for(const row of a){
  const r=by.get(namespace.paymentKey(k,row[1]));
  const next=decode(namespace.paymentDossierHref(k,row,r));
  const back=decode(next.return);
  eq([next.source,next.state,next.ccn,next.payment_kind,next.payment_focus],['hospital','IL',r.ccn,k,'1']);
  eq(next.return,namespace.paymentExactHref(k,row));
  eq([back.state,back.group,back.ordinal,back.sha],['IL','matched-IL',String(row[0]),m.sources[k].source_sha256]);rows++;
 }
 const row=a[0],r=by.get(namespace.paymentKey(k,row[1])),f=setup(patched);
 const p=decode(f.paymentExactHref(k,row));await f.hospitalPaymentResearch(p,{},1);
 const click=elems(f.app,'a').filter(x=>x.value==='Open matched hospital payment dossier');
 eq(click.length,1);eq(click[0].href,f.paymentDossierHref(k,row,r));
 const d=setup(patched);await d.appendHospitalPayment(r,{},1,decode(click[0].href));
 const panel=d.app.children[0], content=panel.children.find(x=>x.id==='payment-dossier-content');
 eq(content.dataset.kind,k);eq(content.dataset.ready,'true');
 const specKeys=a.filter(x=>d.paymentKey(k,x[1])===r.state+':'+r.ccn);
 const exportButton=elems(content,'button').find(x=>x.value==='Export matching payment source records');exportButton.fn();
 eq(d.out[0].rows.slice(1).map(x=>[x[3],...x.slice(5,-1)]),specKeys.map(x=>[x[0],...x[1]]));
 eq(d.out[0].rows[0].at(-1),'Exact payment evidence URL');
 eq(f.calls.includes('cms-hospital-payment/shards/'+shard+'.json'),true);panels++;
}
const a=decoded('payment-hac-unmatched-IL');
const q=setup(patched);await q.hospitalPaymentResearch(decode(q.paymentExactHref(a.k,a.rows[0])),{},1);eq(elems(q.app,'a').some(x=>x.value==='Open matched hospital payment dossier'),false);
eq(q.paymentDossierKind({payment_kind:'payment-mspb-state'}),'');eq(q.paymentDossierKind({payment_kind:'not-present'}),'');eq(q.paymentDossierKind({}),'');
const pair=decoded('payment-mspb-hospital-matched-IL'), origApp=setup(orig),r=by.get(origApp.paymentKey(pair.k,pair.rows[0][1]));await origApp.appendHospitalPayment(r,{},1);
const current=setup(patched);await current.appendHospitalPayment(r,{},1,{payment_kind:'payment-mspb-state'});
eq(current.app.children[0].children.find(x=>x.id==='payment-dossier-content').dataset.kind,origApp.app.children[0].children.find(x=>x.id==='payment-dossier-content').dataset.kind);
let blocked=false;try{q.paymentDossierHref(pair.k,pair.rows[0],{...r,ccn:'000000'})}catch(e){blocked=e.message==='Payment dossier association mismatch'}eq(blocked,true);
eq(patched.includes('&&p.payment_focus==="1"&&paymentDossierKind(p))document.getElementById("hospital-payment")?.scrollIntoView()'),true);
console.log(JSON.stringify({checks, rows, panels, pinnedFiles:Object.keys(hash).length}));
