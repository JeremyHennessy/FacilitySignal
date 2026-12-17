// Read-only pure-logic audit; not browser acceptance.
// node check.mjs SEALED_WATER_JSON EXACT_CANDIDATE_PRODUCT_JS
import fs from 'node:fs';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const bytes=fs.readFileSync(process.argv[2]),sha=createHash('sha256').update(bytes).digest('hex');
assert.equal(sha,'02a8d34a68d6fda12e92fd944c34364440a45d00046897bb6b7f402742427c5b');
const d=JSON.parse(bytes),code=fs.readFileSync(process.argv[3],'utf8'),family='FS-095',col=d.columns[family];
const take=(a,b)=>{const i=code.indexOf('function '+a+'('),j=code.indexOf('function '+b+'(',i+1);assert(i>=0&&j>i);return code.slice(i,j)};
const value=(r,c)=>Object.fromEntries(c.map((x,i)=>[x,r[i]]));
const ids=new Set(),byPair=new Map();
for(const [pair,sets] of Object.entries(d.properties)){
 const rr=sets[family]??[];
 for(const raw of rr){assert(!ids.has(raw[0]));ids.add(raw[0]);}
 if(rr.length)byPair.set(pair,rr);
}
const all=d.sites.map(v=>{const o=value(v,d.columns['FS-182']);return {...o,records:d.properties[o.bin_bbl]??{}}});
const element=(tag,klass,text)=>({tag,klass,text,children:[],append(...v){this.children.push(...v)},setAttribute(){},replaceChildren(...v){this.children=v}});
const add=(e,...v)=>{e.append(...v);return e};
const button=(name,invoke)=>({name,invoke});
const exports=[];
const pure=Function('node','add','waterValues','lazyEvidence','n','table','link','button','controls','csv','waterPin','waterBoundary','waterExactFamilies','waterRoute','location',
 take('waterExactRecordResolver','waterRecordLinkExport')+take('towerInspectionBreakdown','waterList')+'\nreturn towerInspectionBreakdown;'
)(element,add,value,(label,fn)=>({label,children:fn()}),n=>n.toLocaleString('en-US'),(...t)=>element('table',null,t),(name,href)=>({name,href}),button,()=>element('div'),(name,csv)=>exports.push(csv),{sha},'scope',[family],
 o=>{const p=new URLSearchParams(Object.entries(o).filter(([,v])=>v!=null));return '#commercial?'+p;},{origin:'https://jeremyhennessy.github.io',pathname:'/FacilitySignal/product/'});
let scopeCount=0,nonempty=0,exported=0;
for(const boro of [null,...new Set(all.map(s=>s.boro).filter(Boolean))]){
 for(const type of [null,...new Set(all.map(s=>s.factype).filter(Boolean))]){
  const subset=all.filter(r=>(!boro||r.boro===boro)&&(!type||r.factype===type));
  for(const pair of [null,...new Set(subset.map(x=>x.bin_bbl).filter(Boolean))]){
   const rows=subset.filter(r=>!pair||r.bin_bbl===pair),index=new Map();
   for(const r of rows){if(!index.has(r.bin_bbl))index.set(r.bin_bbl,[]);index.get(r.bin_bbl).push(r.row);}
   const expected=new Map();
   for(const [p,rr] of byPair) if(index.has(p))for(const raw of rr)expected.set(raw[0],[p,raw]);
   const route='context=building-water&family=FS-095'+(boro?'&boro='+boro:'');
   const result=pure(d,rows,route);exports.length=0;
   for(const part of result.children.filter(x=>x.label)){
    const bt=part.children.find(x=>x.name==='Export these inspection rows');assert(bt);bt.invoke();
   }
   scopeCount++; if(expected.size)nonempty++;
   const seen=new Set();
   for(const e of exports){
    const [head,...body]=e,at=k=>head.indexOf(k); let labels=new Set();
    for(const r of body){
     const id=r[at('row')]; assert(expected.has(id)&&!seen.has(id));seen.add(id);
     const [prop,raw]=expected.get(id);assert.equal(r[at('building_lot')],prop);
     assert.deepEqual(col.map(k=>r[at(k)]),raw);
     assert.deepEqual(r[at('matching_site_keys')].split(' | ').sort(),index.get(prop).slice().sort());
     assert.equal(r[at('sha256')],sha);
     const href=new URL(r[at('source_row_url')]);const q=new URLSearchParams(href.hash.split('?')[1]);
     assert(index.get(prop).includes(q.get('site')));assert.equal(q.get('record'),id);assert.equal(q.get('back'),route);
     labels.add(r[at('violation_type')]||'Type not reported');
     exported++;
    }
    assert.equal(labels.size,1);
   }
   assert.equal(seen.size,expected.size);
  }
 }
}
console.log(JSON.stringify({scopes:scopeCount,nonempty,exportedRowsAcrossScopes:exported,distinctSourceRows:ids.size,sourceProperties:byPair.size}));
