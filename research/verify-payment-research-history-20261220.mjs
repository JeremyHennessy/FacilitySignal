import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {patchPaymentEvidenceLinks} from './payment-evidence-exact-link-candidate-20261220.mjs';
import {patchPaymentResearchHistory} from './payment-research-history-candidate-20261220.mjs';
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
const before=patchPaymentDossierReturn(patchPaymentEvidenceLinks(orig));
const patched=patchPaymentResearchHistory(before);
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
 const history={state:{sentinel:"preserve"},links:[],replaceState(state,title,href){this.state=state;this.links.push(href);location.hash=href}};
 const ctx={app,location,history,URLSearchParams,URL,node,add,need:(x,e)=>{if(!x)throw Error(e)},baseline:{manifest},serial:1,
 exact:async(path,h)=>{if(!data[path]||h!==hash[path])throw Error('wrong fixture '+path);calls.push(path);return data[path]},
 panel:(title,...v)=>add(node('section','panel',title),...v),pagehead:(...x)=>x,facts:x=>x,table:(h,r)=>({tag:'table',h,r}),
 button:(value,fn)=>({tag:'button',value,fn}),link:(value,href)=>({tag:'a',value,href}),controls:()=>node('controls'),n:String,field:(text,name,value)=>{const c=node('input',null,value);return {tag:'label',name,querySelector:()=>c}},
 stateOpts:()=>[],csv:(name,rows)=>out.push({name,rows}),footnoteMeaning:()=>'',generalValue:x=>x,clinicalFootnotes:async()=>new Map(),providerLink:r=>({tag:'provider',state:r.state,ccn:r.ccn}),directory:async()=>directory};
 const expose=['appendHospitalPayment','hospitalPaymentResearch','paymentKey',...(script.includes('function paymentDossierHref(')?['paymentDossierHref','paymentDossierKind','paymentExactHref']:[]),...(script.includes('function paymentResearchCriteria(')?['paymentResearchCriteria','paymentResearchHash']:[])];
 return {history,location,...new Function(...Object.keys(ctx),route+'\n'+code+';return {'+expose+'}')(...Object.values(ctx)),out,app,calls};
}
const decoded=key=>{const s=data['cms-hospital-payment/shards/'+key+'.json'];return {k:s.dataset,rows:s.rows.map(([o,...v])=>[o,v.map(i=>s.dictionary[i]),s.group])}};

const ed=decoded('payment-mspb-hospital-matched-IL'), k=ed.k, state='IL';
const rowvals=a=>a.r.map(r=>r[0]);
const tableOf=a=>elems(a.app,'table')[0];
const pagerOf=a=>elems(a.app,'div').find(x=>x.cls==='pager');
const current=a=>pagerOf(a).children.find(x=>x.cls==='page-count').value;
const selectors=a=>Object.fromEntries(elems(a.app,'label').filter(x=>x.name).map(x=>[x.name,x.querySelector()]));
const controls=(a,label)=>elems(a.app,'button').find(x=>x.value===label);
const open=async (code,p,hash)=>{const a=setup(code);a.location.hash=hash??'#hospital-payment?kind='+k+'&state='+state;await a.hospitalPaymentResearch(p,{},1);return a};
const initial={kind:k,state}, a=await open(patched,initial);
const baseline=await open(before,initial);
const expect=ed.rows.filter(x=>x[1].some(v=>v.toLowerCase().includes('cent'))).sort((x,y)=>x[1][9].localeCompare(y[1][9])||x[0]-y[0]);
if(expect.length<51)throw Error('Fixture must exercise at least three pages');
for(const f of [a,baseline]){
 const fields=selectors(f);fields.payment_q.value='cent';fields.payment_sort.value='field:9';fields.payment_association.value='one_exact_ccn_state_candidate';
 elems(f.app,'form').at(-1).submit({preventDefault(){}});
 eq(rowvals(tableOf(f)),expect.slice(0,25).map(x=>x[0]));
}
eq(baseline.history.links,[]);eq(baseline.location.hash,'#hospital-payment?kind='+k+'&state=IL');
controls(a,'Next').fn();
eq(rowvals(tableOf(a)),expect.slice(25,50).map(x=>x[0]));
eq(a.history.state.sentinel,'preserve');
const prior=a.location.hash;
eq(decode(prior),{kind:k,state,q:'cent',sort:'field:9',association:'one_exact_ccn_state_candidate',page:'2'});
const first=tableOf(a).r[0], link=elems((first.at(-1).fn(),a.app),'a').find(x=>x.value==='Open exact payment evidence');
eq(decode(link.href),decode(a.paymentExactHref(k,expect[25])));
eq(['q','sort','association','page'].some(x=>x in decode(link.href)),false);
const row=await open(patched,decode(link.href),link.href);
eq(row.history.links.length,0);
eq(tableOf(row).r.map(r=>r[1]),expect[25][1]);
const restored=await open(patched,decode(prior),prior);
eq(current(restored),'Page 2 of '+Math.ceil(expect.length/25));
eq(rowvals(tableOf(restored)),expect.slice(25,50).map(x=>x[0]));
eq(selectors(restored).payment_q.value,'cent');
controls(restored,'Export matching payment source records').fn();
eq(restored.out.at(-1).rows.slice(1).map(r=>r[3]),expect.map(x=>x[0]));
eq(restored.out.at(-1).rows.some(r=>String(r.at(-1)).includes('utm_source')),false);
selectors(restored).payment_q.value='unsubmitted term';
controls(restored,'Next').fn();
eq(rowvals(tableOf(restored)),expect.slice(50,75).map(x=>x[0]));
eq(decode(restored.location.hash).q,'cent');
const bad=await open(patched,{...initial,sort:'field:999',association:'no-such-group',page:'999999'});
eq(current(bad),'Page 7 of 7');
eq(decode(bad.location.hash),{kind:k,state,page:'7'});
eq(bad.paymentResearchCriteria(k,{page:'-2',sort:'field:01'}),{q:'',sort:'ordinal',association:'all',page:1});
const dossier=setup(patched), provider=by.get(dossier.paymentKey(k,ed.rows[0][1]));
await dossier.appendHospitalPayment(provider,{},1,{payment_kind:k});
eq(dossier.history.links.length,0);
eq(dossier.app.children[0].children.find(x=>x.id==='payment-dossier-content').dataset.ready,'true');
const hac=decoded('payment-hac-unmatched-IL'), h=await open(patched,{kind:'payment-hac',state,association:'unmatched_ccn_state'});
// An unsupported association follows normal source semantics and canonicalizes to all; exact unmatched remains unlinked.
const unmatched=await open(patched,decode(h.paymentExactHref(hac.k,hac.rows[0])));
eq(elems(unmatched.app,'a').some(x=>x.value==='Open matched hospital payment dossier'),false);
console.log(JSON.stringify({checks,sourceRows:ed.rows.length,filtered:expect.length,pinnedFiles:Object.keys(hash).length,restoredRows:25}));
