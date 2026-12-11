
import assert from 'node:assert/strict'
import vm from 'node:vm'
import fs from 'node:fs/promises'
import path from 'node:path'
import {webcrypto} from 'node:crypto'
const ROOT=process.argv[2],data=JSON.parse(await fs.readFile(process.argv[3],'utf8'));
const source=(await fs.readFile(path.join(ROOT,'product/product.js'),'utf8')).replace(/window\.addEventListener\("hashchange",[^\n]+\n?$/,'');
const blocked=new Set(),seen=new Set(),downloads=new Map();let stored=0,file=null;
class Element{
 constructor(tag='text',t=''){this.tagName=tag;this.textContent=t;this.children=[];this.dataset={};this.attrs={};this.handlers={}}
 append(...q){this.children.push(...q)}
 replaceChildren(...q){this.children=q}
 replaceWith(next){const i=app.children.indexOf(this);assert(i>=0);app.children[i]=next}
 setAttribute(k,v){this.attrs[k]=v}
 addEventListener(k,v){this.handlers[k]=v}
 remove(){}
 click(){if(this.tagName==='a'&&this.download)file={name:this.download,url:this.href};this.handlers.click?.()}
}
const app=new Element('main');
const document={getElementById:k=>k==='content'?app:null,createElement:k=>new Element(k),createTextNode:t=>new Element('text',t),body:new Element('body')},location={hash:''};
class FixtureUrl extends URL{
 static createObjectURL(blob){const k='blob:fixture-'+downloads.size;downloads.set(k,blob);return k}
 static revokeObjectURL(){}
}
const ctx=vm.createContext({document,location,Node:Element,URL:FixtureUrl,URLSearchParams,TextDecoder,Blob,setTimeout:()=>0,AbortController,structuredClone,crypto:webcrypto,
 localStorage:{getItem(){stored++;return null},setItem(){stored++;throw Error('unexpected browser write')}},
 fetch:async p=>{const k=p.split('?',1)[0].replace(/^\.\.\/web\//,'');seen.add(k);
  if(blocked.has(k))return new Response('{}',{status:200});
  assert(/^[a-zA-Z0-9_/-]+\.json$/.test(k));
  try{return new Response(await fs.readFile(path.join(ROOT,'web',k)))}catch(e){if(e.code==='ENOENT')return new Response('',{status:404});throw e}
 }
});
vm.runInContext(source,ctx);
const api=vm.runInContext('({setup:async signal=>{baseline=await start(signal)},directory,homeCareBrief,homeCareEvidenceInputs,homeCareEvidenceRows,certificationManifest,exactHomeRegistryRequest,loadCertification,verifiedSurveyRegistryItem,route,parse,reset:()=>cache.clear(),setSerial:v=>serial=v})',ctx);
const sig=new AbortController().signal;await api.setup(sig);const manifest=await api.certificationManifest(sig);let exports=0,exactRegistryRefusals=0;
const all=z=>[z,...z.children.flatMap(all)],copy=z=>JSON.parse(JSON.stringify(z));
for(const {provider:tuple,rows:want} of data){
 const [source,state,ccn]=tuple,args={source,state,ccn};
 const record=(await api.directory(source,sig)).find(z=>z.ccn===ccn&&z.state===state);assert(record);
 const got=copy(api.homeCareEvidenceRows(record,await api.homeCareEvidenceInputs(record,sig)));
 assert.deepEqual(got,want.map(z=>[...tuple,...z]));
 location.hash=api.route('home-care-brief',args);api.setSerial(1);app.replaceChildren();
 await api.homeCareBrief(api.parse().p,sig,1);
 const b=app.children.find(x=>x.id==='home-care-regulatory-brief');
 assert.equal(b?.dataset.ready,'true');assert.equal(b.children.filter(x=>x.tagName==='section').length,3);
 assert(app.children.some(x=>x.href===api.route('facility',args)));
 const download=all(b).find(x=>x.textContent==='Download source-linked regulatory brief');
 assert(download);download.click();assert.equal(file.name,'facilitysignal-home-care-regulatory-brief-'+state+'-'+ccn+'.csv');
 const raw=await downloads.get(file.url).text();
 for(const row of got)assert(raw.includes(row.map(v=>'"'+String(v??'').replaceAll('"','""')+'"').join(',')));
 assert(!raw.includes('records=')&&!raw.includes('notice_return='));
 const rr=got.find(x=>x[4]==='exact_historical_registry_observation');
 const query=new URLSearchParams(rr[11].split('?')[1]);
 const sel=api.exactHomeRegistryRequest(query,'iqies',ccn,manifest);
 assert(sel&&sel.source===source&&sel.state===state&&String(sel.ordinal)===rr[9]);
 const {item}=await api.loadCertification('iqies',ccn,sig);
 assert(api.verifiedSurveyRegistryItem(sel.spec,sel,sel.ordinal,item));
 for(const change of [q=>q.append('ordinal',rr[9]),q=>q.set('edition','0'.repeat(64)),q=>q.delete('provider'),q=>q.set('provider','hospice-nonexistent')]){
  const wrong=new URLSearchParams(query);change(wrong);
  assert.equal(api.exactHomeRegistryRequest(wrong,'iqies',ccn,manifest),false);exactRegistryRefusals++;
 }
 for(const [k,v] of [['state',state==='MI'?'CA':'MI'],['ordinal','1']]){
  const wrong=new URLSearchParams(query);wrong.set(k,v);
  const a=api.exactHomeRegistryRequest(wrong,'iqies',ccn,manifest);
  assert(a&&!api.verifiedSurveyRegistryItem(a.spec,a,a.ordinal,item));exactRegistryRefusals++;
 }
 exports++;
 location.hash += '&ccn='+ccn;
 await assert.rejects(api.homeCareBrief(api.parse().p,sig,1),/Ambiguous exact home care provider key/);
}
const r=(await api.directory('home-health',sig)).find(z=>z.ccn==='239074'&&z.state==='MI');
for(const key of ['cms-certification/manifest.json','cms-public-certification-notices/manifest.json']){
 api.reset();blocked.clear();blocked.add(key);await api.setup(sig);
 const y=api.homeCareEvidenceRows(r,await api.homeCareEvidenceInputs(r,sig));
 assert(y.some(z=>z[4]==='exact_historical_group'));
 if(key.includes('cms-certification')){
  assert(y.some(z=>z[3]==='Historical legal notice'&&z[4]==='registry_unverified'&&!z[9]));
  assert(y.some(z=>z[3]==='Historical registry observation'&&z[11]==='#certification-registry?registry=iqies'));
 }
 else {
  assert(y.some(z=>z[3]==='Historical legal notice'&&z[4]==='source_unavailable'&&!z[9]));
  assert(y.some(z=>z[4]==='exact_historical_registry_observation'));
 }
}
assert.equal(stored,0);
console.log(JSON.stringify({status:"PASS_DOM_MODEL_AND_SOURCE_ORACLE",providers:data.length,exports,distinctPinnedReads:seen.size,
corruption:["registry","public notice"],duplicateProviderKeysRejected:true,exactRegistryRefusals,noPortfolioState:true,browser:false}));
