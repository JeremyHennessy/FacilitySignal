import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {patchPaymentEvidenceLinks} from './payment-evidence-exact-link-candidate-20261220.mjs';
const [js,root]=process.argv.slice(2);
const data={},pins={};
function read(p,pin){const b=fs.readFileSync(root+'/'+p);if(createHash('sha256').update(b).digest('hex')!==pin)throw Error('Wrong source '+p);data[p]=JSON.parse(b);pins[p]=pin;return data[p]}
const mm=read('cms-hospital-payment/manifest.json','a3f2fb6f552f007a154b8e60dfeefa8541aec87db1b33a7c6279d4b2bd5344bc');
for(const k of ['payment-mspb-hospital-matched-IL','payment-mspb-state-all','payment-mspb-national-all','payment-mspb-precision-ccn-only','payment-hac-unmatched-IL','payment-hrrp-unmatched-IL'])read('cms-hospital-payment/shards/'+k+'.json',mm.shards[k].sha256);
const d=read('public-directory/hospital.json','222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a');
const dirManifest=read('public-directory/manifest.json','fa392edb9108636fd4c2293147c7832fc5734759a6524bc2cdb321c8958c343b');
await verify(fs.readFileSync(js,'utf8'),data,pins,d,dirManifest,patchPaymentEvidenceLinks,URLSearchParams,URL,console);
async function verify(orig,data,pins,d,dirManifest,patch,URLSearchParams,URL,console){
 let n=0;const eq=(a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(JSON.stringify([a,b]).slice(0,420));n++};
 const scope='https://jeremyhennessy.github.io/FacilitySignal/product/';
 const get=u=>Object.fromEntries(new URLSearchParams((u.split('?').at(-1))));
 function setup(text) {
  const route=text.slice(text.indexOf('function route(view'),text.indexOf('\n',text.indexOf('function route(view')));
  const code=text.slice(text.indexOf('const paymentPin='),text.indexOf('/* Current PCHQR'));
  const node=(tag,cls,value)=>({tag,cls,value,children:[],append(...v){this.children.push(...v)},addEventListener(k,fn){this[k]=fn},replaceChildren(...v){this.children=v},scrollIntoView(){}});
  const add=(first,...v)=>{first.append(...v);return first};
  const app=node('main'),out=[],calls=[];
  const location={origin:'https://jeremyhennessy.github.io',pathname:'/FacilitySignal/product/',search:'?utm_source=private-campaign'};
  const ctx={app,location,URLSearchParams,URL,node,add,need:(x,m)=>{if(!x)throw Error(m)},exact:async(path,hash)=>{if(pins[path]!==hash||!data[path])throw Error('Unpinned source '+path);calls.push(path);return data[path]},baseline:{manifest:dirManifest},serial:1,panel:(name,...v)=>add(node('panel',null,name),...v),pagehead:(...v)=>v,table:(h,r)=>({tag:'table',h,r}),facts:x=>x,button:(value,fn)=>({tag:'button',value,fn}),link:(value,href)=>({tag:'a',value,href}),controls:()=>node('controls'),n:String,field:(value,_,v)=>({value,querySelector:()=>({value:v})}),stateOpts:()=>[],csv:(name,rows)=>out.push({name,rows}),footnoteMeaning:()=>'',generalValue:x=>x,clinicalFootnotes:async()=>new Map(),providerLink:r=>({tag:'provider',ccn:r.ccn,state:r.state}),directory:async()=>d.records.map(x=>({...x,source:'hospital'}))};
  const a=new Function(...Object.keys(ctx),route+'\n'+code+';return {paymentExport,hospitalPaymentResearch'+(text.includes('function paymentExactHref(')?',paymentExactHref,paymentExactRequest':'')+'}')(...Object.values(ctx));
  return {...a,out,app,calls};
 }
 const patched=patch(orig),collect=(v,tag)=>v?.tag===tag?[v]:[...(v?.children??[])].flatMap(x=>collect(x,tag));
 const a=setup(patched),m=data['cms-hospital-payment/manifest.json'];let checked=0;
 const shots={};
 for(const [path,x] of Object.entries(data))if(path.includes('/shards/')){
  const {dataset:k,group:g}=x,rows=x.rows.map(([o,...inds])=>[o,inds.map(i=>x.dictionary[i]),g]);
  const state=/^(matched|unmatched)-/.test(g)?g.slice(-2):'';
  a.paymentExport(k,rows);
  const csv=a.out.at(-1).rows;eq(csv.length,rows.length+1);
  for(const [i,row] of rows.entries()){
   const href=a.paymentExactHref(k,row),p=get(href);
   eq(p,{kind:k,...(state?{state}:{}),group:g,ordinal:String(row[0]),edition:'2026-11-12',sha:m.sources[k].source_sha256});
   eq(a.paymentExactRequest(k,state,p),{group:g,ordinal:row[0]});
   eq(csv[i+1].slice(5,-1),row[1]);eq(csv[i+1].at(-1),scope+href);checked++;
  }
  shots[k]={row:rows[0],path};
 }
 const before=setup(orig);before.paymentExport('payment-mspb-hospital',[shots['payment-mspb-hospital'].row]);
 eq(before.out[0].rows[0].includes('Exact payment evidence URL'),false);
 for(const [k,{row,path}] of Object.entries(shots)){
  const q=setup(patched),p=get(q.paymentExactHref(k,row));await q.hospitalPaymentResearch(p,{},1);
  eq(q.calls.filter(x=>x.includes('/shards/')&&x.endsWith(path.split('/').at(-1))),[path]);
  const tables=collect(q.app,'table');eq(tables[0].r.map(x=>x[1]),row[1]);
  const nav=collect(q.app,'provider');eq(nav.length,row[2].startsWith('matched-')?1:0);
  collect(q.app,'button').find(x=>x.value==='Export this payment source record').fn();
  eq(q.out[0].rows.length,2);eq(q.out[0].rows[1].slice(5,-1),row[1]);
  eq(q.out[0].rows[1].at(-1),scope+q.paymentExactHref(k,row));
 }
 const k='payment-hac',row=shots[k].row,p=get(a.paymentExactHref(k,row));
 for(const [input,wanted] of [[{...p,state:'CA'},'Invalid exact payment source link'],[{...p,group:'matched-IL',ordinal:'0'},'Invalid exact payment source link'],[{...p,edition:'2026-10-01'},'Invalid exact payment source link'],[{...p,sha:'bad'},'Invalid exact payment source link'],[{...p,kind:'payment-hrrp'},'Invalid exact payment source link'],[{...p,ordinal:String(row[0]===1?2:1)},'Exact payment source row not found in the pinned shard'],[{kind:k,state:'IL',ordinal:'1'},'Invalid exact payment source link']]){
   let msg;try{await setup(patched).hospitalPaymentResearch(input,{},1)}catch(e){msg=e.message}eq(msg,wanted);
 }
 const q=setup(patched);await q.hospitalPaymentResearch({kind:'payment-mspb-hospital',state:'IL'}, {},1);
 collect(q.app,'button').find(x=>x.value==='Export matching payment source records').fn();
 eq(q.out.at(-1).rows.length,173);
 eq(q.out.at(-1).rows.slice(1).some(v=>v.at(-1).includes('utm_source')),false);
 console.log(JSON.stringify({assertions:n,rows:checked,scenarios:Object.keys(shots).length,normalIllinoisRows:172}));
}
