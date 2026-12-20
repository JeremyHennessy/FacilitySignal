import fs from 'node:fs';
import assert from 'node:assert/strict';
import {patchFinalCatalogNavigation as patch} from './final-catalog-navigation-candidate-20261220.mjs';
const source=fs.readFileSync(process.argv[2]??'product/product.js','utf8');
run(source,patch,assert,console,URLSearchParams);
function run(source,patch,assert,console,URLSearchParams){
 const draft=patch(source);let checks=0;
 const eq=(a,b)=>{assert.deepEqual(a,b);checks++;};
 const pick=(text,start,end)=>text.slice(text.indexOf(start),text.indexOf(end,text.indexOf(start)));
 function fixture(text,opts={}){
  const location={hash:'#hospital-final-catalog?kind=remaining-psi-precision&state=AL'},hist=[];
  const history={state:null,replaceState:(_,x,h)=>{hist.push(h);location.hash=h;}};
  const rows=Array.from({length:63},(_,i)=>[i+1,[i===62?'Other':'Sample Hospital',String(190-i),i===0?null:'1'],'matched-exact']);
  const k='remaining-psi-precision',fields=['Facility Name','Metric','Sample Size'];
  const record={source:'hospital',state:'AL',ccn:'010001',name:'Sample Hospital'};
  function node(tag,css,value){return {tag,children:[],text:value,classList:{add(){}},append(...p){this.children.push(...p.flat())},replaceChildren(...p){this.children=[...p]},scrollIntoView(){},addEventListener(n,fn){this[n]=fn}}}
  const add=(first,...rest)=>{first.append(...rest);return first;};
  const field=(label,name,val,options)=>{const input={value:val};return {input,querySelector:()=>input}};
  const button=(value,fn)=>({text:value,fn});
  const table=(headers,body)=>{const t=node('table');t.rows=body;return t;};
  const exports=[];
  const args={location,history,node,add,field,button,table,n:String,link:(label,href)=>({label,href}),sourceLabel:String,URLSearchParams,
    finalCatalogSpecs:{[k]:{fields,association:'hospital'}},need:(v,s)=>{if(!v)throw Error(s)},
    finalCatalogExport:(m,k,matches)=>exports.push(matches.map(r=>r[0])),
    finalCatalogCell:x=>x,finalCatalogAssociation:()=> 'Exact candidate',
    finalCatalogValue:(m,k,v,f)=>v[fields.indexOf(f)],finalCatalogKey:()=> 'AL:010001',finalCatalogDetails:(m,k,r)=>r};
  const code=pick(text,'function route(view','\n')+'\n'+pick(text,'function providerLink(','\n')+'\n'+pick(text,'function catalogSortMode','function catalogResearchOrigin')+pick(text,'function finalCatalogTable','async function finalCatalogResearch');
  const render=new Function(...Object.keys(args),code+';return finalCatalogTable')(...Object.values(args)),sec=node('section');
  render(sec,{sources:{[k]:{}}},k,rows,{state:'AL',by:new Map([['AL:010001',record]]),...opts});
  const [form,result]=sec.children;
  const pager=name=>result.children[3].children.find(x=>x.text===name)?.fn();
  const first=()=>result.children[2].rows?.[0]?.[0];
  const returnHash=()=>new URLSearchParams(result.children[2].rows[0][1].children[0].href.split('?')[1]).get('return');
  const submit=(q,s='ordinal')=>{form.children[0].input.value=q;form.children[1].input.value=s;form.submit({preventDefault(){}});};
  return {location,hist,pager,first,returnHash,submit,form,result,exports};
 }
 const old=fixture(source);old.submit('Sample','field:1');old.pager('Next');eq(old.hist,[]);eq(new URLSearchParams(old.returnHash().split('?')[1]).get('q'),null);
 const neo=fixture(draft);eq(neo.hist,[]);eq(neo.first(),1);eq(neo.form.children[0].input.maxLength,100);
 neo.submit('  Sample  ','field:1');eq(neo.first(),62);eq(neo.hist.length,1);
 neo.pager('Next');eq(neo.first(),37);eq(neo.hist.length,2);
 const context=new URLSearchParams(neo.returnHash().split('?')[1]);eq([...context],[['kind','remaining-psi-precision'],['state','AL'],['q','Sample'],['sort','field:1'],['page','2']]);eq(neo.returnHash(),neo.location.hash);
 const restored=fixture(draft,{...Object.fromEntries(context),query:context.get('q')});eq(restored.first(),37);eq(restored.hist,[]);restored.result.children[1].fn();eq(restored.exports[0].length,62);eq(restored.exports[0][0],62);
 neo.pager('Previous');eq(neo.first(),62);eq(neo.location.hash.includes('page='),false);
 eq(fixture(draft,{query:'Sample',sort:'invalid:2',page:'-1'}).first(),1);eq(fixture(draft,{query:'Sample',sort:'field:99',page:'99999'}).first(),51);
 const dossier=fixture(draft,{dossier:true});dossier.submit('Sample','field:1');dossier.pager('Next');eq(dossier.hist,[]);
 const no=fixture(draft);no.submit('missing string & +#');eq(no.result.children[1].disabled,true);eq(new URLSearchParams(no.location.hash.split('?')[1]).get('q'),'missing string & +#');
 eq(draft.includes('finalCatalogTable(sec,m,k,rows,{query:q,state,sort:p.sort,page:p.page,by})'),true);
 eq(pick(source,'function route(view','function finalCatalogTable'),pick(draft,'function route(view','function finalCatalogTable'));
 eq(source.slice(source.indexOf('async function appendFinalCatalog')),draft.slice(draft.indexOf('async function appendFinalCatalog')));
 console.log(checks+' exact staged-navigation checks');
}
