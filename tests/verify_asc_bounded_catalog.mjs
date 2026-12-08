import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {createContext,runInContext} from 'node:vm';
import {join} from 'node:path';
const [app,data]=process.argv.slice(2);
const source=readFileSync(join(app,'product/product.js'),'utf8');
const start=source.indexOf('const catalogRoot='),end=source.indexOf('function catalogExport(',start);
assert.ok(start>=0&&end>start);
const files=join(data,'cms-held-factual-asc');
const digest=bytes=>createHash('sha256').update(bytes).digest('hex');
const key='catalog-asc-quality-facility';
const productionPath=readFileSync(join(files,'manifest.json'));
const manifest=JSON.parse(productionPath);
function harness({abortAt=0, corrupt=false, missing=false}={}){
 let active=0,peak=0,filesRead=0;const controller=new AbortController();
 const need=(v,msg)=>{if(!v)throw Error(msg)};
 async function exact(path,hash,sg){
   assert.ok(!sg.aborted);const isShard=path.includes('/shards/');let ordinal=0;
   if(isShard){active++;peak=Math.max(peak,active);ordinal=++filesRead;}
   await new Promise(resolve=>setImmediate(resolve));
   if(isShard)active--;
   if(ordinal&&ordinal===abortAt)controller.abort();
   if(ordinal===1&&missing)throw Error('Source unavailable');
   const bytes=readFileSync(join(data,path));assert.equal(digest(bytes),hash);
   const value=JSON.parse(bytes);
   if(ordinal===1&&corrupt)value.rows[0][0]=9999999;
   return value;
 }
 const scope=createContext({need,exact});
 runInContext(source.slice(start,end),scope);
 return {invoke:async(state,onProgress)=>scope.catalogRows(await scope.catalogASCManifest(controller.signal),key,state,controller.signal,undefined,false,onProgress),stats:()=>({peak,filesRead,active})};
}
const h=harness(),p=[];
const all=await h.invoke('',(done,total)=>p.push([done,total]));
assert.deepEqual(h.stats(),{peak:8,filesRead:54,active:0});
assert.deepEqual(p,[[8,54],[16,54],[24,54],[32,54],[40,54],[48,54],[54,54]]);
assert.equal(all.length,5786);
let full=0;
const expected=new Map();
for(const [name,pin] of Object.entries(manifest.shards)){
 const data=JSON.parse(readFileSync(join(files,'shards',name+'.json')));
 assert.equal(data.rows.length,pin.rows);
 for(const row of data.rows){expected.set(row[0],row.slice(1).map(i=>data.dictionary[i]));full++;}
}
assert.equal(full,all.length);
for(const row of all)assert.equal(JSON.stringify(row[1]),JSON.stringify(expected.get(row[0])));
assert.equal(all[0][0],1);assert.equal(all.at(-1)[0],5786);
const local=harness();const state=await local.invoke('CA');
assert.ok(state.length>0&&state.every(x=>x[2]==='unmatched-CA'));
assert.equal(local.stats().peak,1);
const u=harness({abortAt:3});await assert.rejects(u.invoke(''),/abort/i);assert.equal(u.stats().filesRead,8);
const c=harness({corrupt:true});await assert.rejects(c.invoke(''),/ASC\/IPF source row/);assert.equal(c.stats().filesRead,8);
const f=harness({missing:true});await assert.rejects(f.invoke(''),/Source unavailable/);assert.equal(f.stats().filesRead,8);
console.log(JSON.stringify({population:all.length,fieldValues:46*all.length,maxConcurrent:h.stats().peak,previousIndependentDispatch:54,stateCount:state.length,failClosed:3}));
