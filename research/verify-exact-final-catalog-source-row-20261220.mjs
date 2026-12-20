import fs from 'node:fs';
import assert from 'node:assert/strict';
import {patchExactFinalCatalogRow as patch} from './exact-final-catalog-source-row-candidate-20261220.mjs';
import {patchFinalCatalogNavigation} from './final-catalog-navigation-candidate-20261220.mjs';
const [sourcePath='product/product.js',web='web']=process.argv.slice(2);
const source=fs.readFileSync(sourcePath,'utf8'),path=web+'/cms-hospital-remaining-structured/';
const m=JSON.parse(fs.readFileSync(path+'manifest.json','utf8'));
const shard=JSON.parse(fs.readFileSync(path+'shards/remaining-psi-precision-matched-IL.json','utf8'));
await run(source,m,shard,patch,patchFinalCatalogNavigation,assert,URLSearchParams,console);

async function run(source,m,shard,patch,patchNavigation,assert,URLSearchParams,console){
 let count=0;const eq=(a,b)=>{assert.deepEqual(a,b);count++};
 const k='remaining-psi-precision',src=m.sources[k];
 const rows=shard.rows.map(r=>[r[0],r.slice(1).map(d=>shard.dictionary[d]),shard.group]);
 const row=rows.find(r=>r[0]===13599);eq(rows.length,1947);eq(row[1][0],'140288');
 const pick=(s,a,b)=>s.slice(s.indexOf(a),s.indexOf(b,s.indexOf(a)));
 function fixture(s){
  const app=node('main'),exports=[],requests=[];
  function node(tag,css,text){return {tag,text,children:[],append(...x){this.children.push(...x.flat())},classList:{add(){}}};}
  const add=(a,...b)=>{a.append(...b);return a}, panel=(title,...x)=>add(node('section',null,title),...x);
  const need=(ok,msg)=>{if(!ok)throw Error(msg)};
  const g={app,serial:1,baseline:{manifest:{jurisdictions:['IL','AL']}},URLSearchParams,node,panel,need,
  facts:x=>({facts:x}),table:(headers,values)=>({...node('table'),headers,values}),
  pagehead:(...x)=>({head:x}),button:(label,fn)=>({label,fn}),link:(label,href)=>({label,href}),
  csv:(...a)=>exports.push(a), generalValue:String,n:String,
  directory:async()=>[],
  finalCatalogManifest:async f=>{requests.push(f);return m},
  finalCatalogRows:async(_,type,state)=>type===k&&state==='IL'?rows:[]};
  const body=pick(s,'function route(view','\n')+'\n'+pick(s,'const finalCatalogSpecs=','async function finalCatalogManifest')+pick(s,'function finalCatalogAssociation','async function appendFinalCatalog');
  const f=new Function(...Object.keys(g),body+';return {finalCatalogDetails,finalCatalogResearch}')(...Object.values(g));
  return {...f,app,exports,requests};
 }
 eq(source.includes('function finalCatalogRowLink('),false);
 for(const s of [patch(source),patch(patchNavigation(source)),patchNavigation(patch(source))]){
  const c=fixture(s),detail=c.finalCatalogDetails(m,k,row),p=Object.fromEntries(new URLSearchParams(detail.children.at(-1).href.split('?')[1]));
  eq([p.kind,p.state,p.ordinal,p.pin,p.projection],[k,'IL','13599',src.source_sha256,m.summary[k].literal_sha256||m.summary[k].public_projection_sha256]);
  await c.finalCatalogResearch(p,{aborted:false},1);
  eq(c.app.children[0].head[1],'Exact CMS source record');eq(c.app.children[1].href,'#hospital-final-catalog?kind='+k+'&state=IL');
  const found=c.app.children[2];eq(found.text,'CMS source record 13599');eq(found.children[2].values[0][1],'140288');
  found.children.at(-1).fn();eq(c.exports[0][1][1],['2026-11-12',src.dataset_id,src.source_sha256,13599,...row[1]]);
  for(const bad of [{...p,ordinal:'013599'},{...p,pin:'0'.repeat(64)},{...p,projection:'0'.repeat(64)},{...p,kind:'remaining-spending-claim'}, {...p,ordinal:''}]){
   const q=fixture(s);await assert.rejects(q.finalCatalogResearch(bad,{aborted:false},1),/does not match/);count++;eq(q.requests,[]);eq(q.app.children,[]);
  }
  const wrong=fixture(s);await assert.rejects(wrong.finalCatalogResearch({...p,state:'AL'},{aborted:false},1),/not available in this selected scope/);count++;eq(wrong.app.children,[]);
  const stale=fixture(s);await stale.finalCatalogResearch(p,{aborted:false},0);eq(stale.app.children,[]);
  const aborted=fixture(s);await aborted.finalCatalogResearch(p,{aborted:true},1);eq(aborted.app.children,[]);
 }
 console.log(count+' exact catalog-row checks');
}
