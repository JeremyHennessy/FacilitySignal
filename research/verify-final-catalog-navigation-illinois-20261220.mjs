// Requires matching public deployed product.js, structured manifest, hospital directory and Illinois PSI shard.
// Usage: node <this file> <deployed js> <public file directory> <patch module>
import fs from 'node:fs';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const [js,data,mod]=process.argv.slice(2);
const patch=(await import(pathToFileURL(resolve(mod)))).patchFinalCatalogNavigation;
const digest=v=>createHash('sha256').update(v).digest('hex'), read=n=>fs.readFileSync(resolve(data,n));
const orig=fs.readFileSync(js,'utf8');
let count=0;
const eq=(a,b)=>{assert.deepEqual(a,b);count++};
eq(digest(orig),'53da047d54cb5b48f584cd46c02e16256ebaa23126c668d7ef047f9a233d6161');
const k='remaining-psi-precision', state='IL';
const pins={
 'manifest.json':'29cc4cce39e7a4f1a10c07d00b58473cf9e208f2ba6b787f927134b3fff93c0c',
 'hospital.json':'222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a',
 'remaining-psi-precision-matched-IL.json':'50e2b8ad9490288e51a7e55cb41f7b766e7e1f998f1590f4dedaf96b2a0866e8'
};
async function exact(path,pin){const n=path.split('/').at(-1),bytes=read(n);eq(pin,pins[n]);eq(digest(bytes),pin);return JSON.parse(bytes);}
const dirs=await exact('hospital.json',pins['hospital.json']);
eq(dirs.records.length,5435);
const by=new Map(dirs.records.map(r=>[r.state+':'+r.ccn,{...r,source:'hospital'}]));
const arg=async(text,loc,query='')=>{
 const location={hash:loc},hist=[],exports=[];
 const history={state:null,replaceState:(_,unused,x)=>{hist.push(x);location.hash=x}};
 function node(tag,css,value){return {tag,children:[],text:value,classList:{add(){}},append(...p){this.children.push(...p.flat())},replaceChildren(...p){this.children=[...p]},scrollIntoView(){},addEventListener(n,fn){this[n]=fn}}}
 const add=(first,...rest)=>{first.append(...rest);return first;};
 const field=(label,name,val)=>{const input={value:val};return {input,querySelector:()=>input}};
 const button=(value,fn)=>({text:value,fn});const table=(headers,rows)=>({headers,rows});
 const a={exact,need:(v,msg)=>assert.ok(v,msg),location,history,node,add,field,button,table,n:String,sourceLabel:String,
   link:(label,href)=>({label,href}),generalValue:String,csv:(...x)=>exports.push(x)};
 const start=(begin,end)=>text.slice(text.indexOf(begin),text.indexOf(end,text.indexOf(begin)));
 const code=start('function route(view','\n')+'\n'+start('function providerLink(','\n')+'\n'+start('function catalogSortMode','function catalogResearchOrigin')+start('const finalCatalogPacks=','async function finalCatalogResearch');
 const {finalCatalogManifest,finalCatalogRows,finalCatalogTable}=new Function(...Object.keys(a),code+';return {finalCatalogManifest,finalCatalogRows,finalCatalogTable}')(...Object.values(a));
 const m=await finalCatalogManifest('structured');const rows=await finalCatalogRows(m,k,state,null,by);
 const q=new URLSearchParams(loc.split('?')[1]),opts=Object.fromEntries(q);
 const sec=node('section');finalCatalogTable(sec,m,k,rows,{...opts,query:opts.q||query,by});
 const [form,result]=sec.children;
 return {m,rows,hist,location,export:()=>{result.children[1].fn();return exports[0]},links:()=>result.children[2].rows,
  submit:(q,s)=>{form.children[0].input.value=q;form.children[1].input.value=s;form.submit({preventDefault(){}})},
  page:t=>result.children[3].children.find(x=>x.text===t)?.fn()};
};
const base='#hospital-final-catalog?kind='+k+'&state='+state;
const before=await arg(orig,base),after=await arg(patch(orig),base);
const manifest=JSON.parse(read('manifest.json')), sh=JSON.parse(read('remaining-psi-precision-matched-IL.json'));
const independentlyDecoded=sh.rows.map(row=>[row[0],row.slice(1).map(i=>sh.dictionary[i]),'matched-IL']);
eq(before.rows,independentlyDecoded);eq(after.rows,independentlyDecoded);eq(after.rows.length,1947);
const fields=manifest.sources[k].fields.map(f=>f.field),i=fields.indexOf('Facility Name'),query='HOSPITAL';
const expected=independentlyDecoded.filter(([o,v])=>v.some(s=>s.toLowerCase().includes(query.toLowerCase())))
 .sort((a,b)=>a[1][i].localeCompare(b[1][i])||a[0]-b[0]);
for(const table of [before,after]){
 table.submit(query,'field:'+i);table.page('Next');
 eq(table.links().map(row=>row[0]),expected.slice(25,50).map(r=>r[0]));
 const [name,rows]=table.export();eq(name,'facilitysignal-'+k+'.csv');
 eq(rows[0],['Source edition','Dataset ID','Source SHA-256','Source ordinal',...fields]);
 eq(rows.slice(1),expected.map(([o,v])=>['2026-11-12',manifest.sources[k].dataset_id,manifest.sources[k].source_sha256,o,...v]));
}
eq(before.hist,[]);
const back=(table)=>Object.fromEntries(new URLSearchParams(table.links()[0][1].children[0].href.split('?')[1]));
const old=back(before),neo=back(after);eq(old.return,base);eq(neo.return,after.location.hash);
eq(neo.state,'IL');eq(neo.ccn,expected[25][1][fields.indexOf('Facility ID')]);
eq(new URLSearchParams(neo.return.split('?')[1]).get('page'),'2');
const line=orig.split('\n').find(l=>l.startsWith('async function facility(')),expression=line.slice(line.indexOf('const back=')+11,-1);
const safeBack=new Function('p','r','route','return '+expression);
eq(safeBack(neo,{},()=>{throw Error('unexpected fallback')}),neo.return);
const restored=await arg(patch(orig),neo.return);eq(restored.hist,[]);
eq(restored.links().map(r=>r[0]),after.links().map(r=>r[0]));eq(restored.export(),after.export());
console.log(JSON.stringify({checks:count,sourceRows:independentlyDecoded.length,matchedRows:expected.length,pageTwoOrdinal:expected[25][0],ccn:neo.ccn,provider:by.get('IL:'+neo.ccn).name}));
