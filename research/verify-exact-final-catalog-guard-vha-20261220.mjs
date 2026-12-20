import fs from 'node:fs';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {patchExactFinalCatalogRow} from './exact-final-catalog-source-row-candidate-20261220.mjs';
const [product='product/product.js',root='web']=process.argv.slice(2);
const read=p=>fs.readFileSync(root+'/'+p);
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
await check(fs.readFileSync(product,'utf8'),patchExactFinalCatalogRow,read,sha,assert,URLSearchParams,console);
async function check(source,patch,read,sha,assert,URLSearchParams,console){
 let assertions=0;const eq=(a,b)=>{assert.deepEqual(a,b);assertions++};
 const update='catalog-data-updates',vha='remaining-vha-behavioral';
 const updatePath='cms-update-cells/shards/update-metadata-all.json',vhaPath='cms-hospital-remaining-vha/shards/remaining-vha-behavioral-vha-unlinked-AL.json';
 const ReadJSON=p=>JSON.parse(String(read(p)));
 const independent=ReadJSON(updatePath), vm=ReadJSON(vhaPath);
 const target=new Set(independent.rows.filter(r=>r[1]===null||r[2]===null||r[1]==='').map(r=>r[0]));
 eq(independent.rows.length,1305);eq(target.size,91);eq(vm.rows.length,15);
 const text=patch(source);
 const pick=(s,a,b)=>s.slice(s.indexOf(a),s.indexOf(b,s.indexOf(a)));
 const body=pick(text,'function route(view','\n')+'\n'+pick(text,'const finalCatalogPacks=','async function appendFinalCatalog');
 function fixture(){
  function node(tag,css,value){return {tag,value,children:[],classList:{add(){}},append(...x){this.children.push(...x.flat())}}}
  const add=(a,...b)=>{a.append(...b);return a},panel=(title,...x)=>add(node('section',null,title),...x);
  const app=node('main'), exports=[], loads=[];
  const cache=new Map();
  const a={app,serial:1,baseline:{manifest:{jurisdictions:['AL','IL']}},URLSearchParams,node,panel,
    need:assert.ok,facts:x=>({facts:x}),table:(head,rows)=>({...node('table'),head,rows}),pagehead:(...x)=>({head:x}),
    button:(label,fn)=>({label,fn}),link:(label,href)=>({label,href}),generalValue:v=>v===''?'Not reported':String(v),n:String,
    csv:(...x)=>exports.push(x),directory:()=>{throw Error('Unqualified provider lookup');},
    exact:async(path,pin)=>{loads.push(path);if(!cache.has(path)){const raw=read(path);eq(sha(raw),pin);cache.set(path,JSON.parse(String(raw)))}return cache.get(path);}};
  const x=new Function(...Object.keys(a),body+';return {finalCatalogManifest,finalCatalogRows,finalCatalogResearch,finalCatalogRowLink}')(...Object.values(a));
  return {...x,app,exports,loads};
 }
 const a=fixture(),signal={aborted:false};
 const um=await a.finalCatalogManifest('updates'),uv=await a.finalCatalogRows(um,update,'',signal);
 const hm=await a.finalCatalogManifest('vha'),hv=await a.finalCatalogRows(hm,vha,'AL',signal);
 eq(uv.map(([o,v])=>[o,...v]),independent.rows);
 eq(hv.map(([o,v])=>[o,...v]),vm.rows.map(([o,...v])=>[o,...v.map(i=>vm.dictionary[i])]));
 for(const [m,k,r] of [...uv.filter(x=>target.has(x[0])).map(r=>[um,update,r]),...hv.map(r=>[hm,vha,r])]){
  const p=Object.fromEntries(new URLSearchParams(a.finalCatalogRowLink(m,k,r).split('?')[1]));
  eq(p.state,k===vha?'AL':undefined);eq(p.ordinal,String(r[0]));
  const sourceRow=r[1];const before=a.app.children.length;
  await a.finalCatalogResearch(p,signal,1);const [title,back,sec]=a.app.children.slice(before);
  eq(title.head[1],'Exact CMS source record');eq(back.label,'Back to this CMS catalog');
  eq(sec.value,'CMS source record '+r[0]);
  const fieldVals=sec.children[2].rows.map(x=>x[1]);
  eq(fieldVals,sourceRow.map(v=>v===null?'Withheld — publication guard':v===''?'Not reported':String(v)));
  if(k===vha)eq(sec.children[0].facts.find(([key])=>key==='Association')[1],'VHA source-native identity; unlinked');
  sec.children.at(-1).fn();let [name,data]=a.exports.at(-1);
  eq(name,'facilitysignal-'+k+'.csv');eq(data.length,2);
  eq(data[1].slice(4,4+sourceRow.length),sourceRow);
  if(k===update)eq(data[1].slice(4+sourceRow.length),sourceRow.map(v=>v===null?'guard_withheld':v===''?'publisher_blank':'published_literal'));
  else eq(data[1].length,4+sourceRow.length);
  eq(a.app.children.length,before+3);
 }
 eq(a.exports.length,106);eq([...new Set(a.loads)].sort(),['cms-hospital-remaining-vha/manifest.json',vhaPath,'cms-update-cells/manifest.json',updatePath].sort());
 console.log(assertions+' catalog provenance checks (91 update rows, 15 VHA rows)');
}
