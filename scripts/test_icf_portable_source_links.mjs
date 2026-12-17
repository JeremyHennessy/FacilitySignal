import assert from 'node:assert/strict';
import {readFileSync,readdirSync} from 'node:fs';
import {createHash} from 'node:crypto';
import vm from 'node:vm';
const path=process.argv[2]||new URL('../product/product.js',import.meta.url);
const s=readFileSync(path,'utf8');
const cut=(a,b)=>s.slice(s.indexOf(a),s.indexOf(b,s.indexOf(a)+1));
const context={URLSearchParams,fiscalDate:day=>/^\d{4}-\d\d-\d\d$/.test(day)&&new Date(day).toISOString().slice(0,10)===day,need:(b,m)=>assert.ok(b,m)};
vm.createContext(context);
vm.runInContext(cut('function route(', '\n')+cut('const extensionQcorSources=', 'function extensionQcorBucket(')+cut('const icfReducedSid=', 'function icfReducedGroup(sec'),context);
const source={source_capture:'2026-11-26T13:31:38.243816+00:00',source_sha256:'4522aff6cf8242a7315814d1629c58729c2a17971038b51a3e717780ca8e4dda'};
const ref={sid:'FS-031',ccn:'10G087',event:'HWLQ11',date:'2025-07-30',edition:source.source_sha256};
const rows=[[61928,'HWLQ11',ref.date,'memo'],[61929,'HWLQ11',ref.date,'nonmemo_tag'],[61930,'HWLQ11',ref.date,'nonmemo_tag']];
const exp=(r=ref,vals=rows,v=source)=>context.icfReducedExportRows(v,r,vals,true);
const strings=x=>JSON.stringify(x);
const legacy=context.icfReducedExportRows(source,ref,rows);
assert.equal(strings(exp().map(row=>row.slice(0,10))),strings(legacy));
assert.equal(exp()[1][4],'');assert.equal(exp()[1][9],'memo');
for(const r of [{...ref,sid:'FS-028'},{...ref,edition:'unknown'},{...ref,observation:'61928'},{...ref,ccn:'not-source'}])assert.throws(()=>exp(r));
for(const vals of [[],[rows[0],rows[0]],[[385314,...rows[0].slice(1)]],[[61928,'different',...rows[0].slice(2)]]])assert.throws(()=>exp(ref,vals));
const href=exp()[1][11], parsed=new URLSearchParams(new URL(href).hash.split('?')[1]);
assert.equal(context.icfReducedGroupRows(rows,context.icfReducedGroupRef(parsed)).length,1);
parsed.set('observation','61931');
assert.equal(context.icfReducedGroupRows(rows,context.icfReducedGroupRef(parsed)).length,0);
const special={...ref,event:'A&B+ #2026/07'};
assert.equal(new URLSearchParams(new URL(exp(special,[[61928,special.event,ref.date,'memo']])[1][11]).hash.split('?')[1]).get('event'),special.event);
if(process.argv[3]){
 const dir=process.argv[3], manifest=JSON.parse(readFileSync(dir+'/manifest.json'));
 assert.equal(createHash('sha256').update(readFileSync(dir+'/manifest.json')).digest('hex'),'4f056c74aee5d710400dda02cff06c3350f48fa571c883431c9249439d09afe5');
 const seen=new Set();let groupCount=0,memos=0,identifiers=0,shards=0;
 for(const file of readdirSync(dir+'/shards').filter(n=>/^FS-031-\d+\.json$/.test(n))){
  const bytes=readFileSync(dir+'/shards/'+file),pack=JSON.parse(bytes);++shards;
  assert.equal(createHash('sha256').update(bytes).digest('hex'),manifest.shards[pack.bucket].sha256);
  for(const [ccn,record] of Object.entries(pack.records)){
   identifiers++;assert.equal(record.directory_candidates.length,0);const groups=new Map();
   for(const row of record.rows){const key=JSON.stringify(row.slice(1,3));if(!groups.has(key))groups.set(key,[]);groups.get(key).push(row);}
   for(const rs of groups.values()){
    const first=rs[0],g={...ref,ccn,event:first[1],date:first[2]},a=exp(g,rs);groupCount++;
    for(let i=0;i<rs.length;i++){
     const row=rs[i],url=new URL(a[i+1][11]),p=context.icfReducedGroupRef(new URLSearchParams(url.hash.split('?')[1]));
     assert.equal(url.origin+url.pathname,'https://jeremyhennessy.github.io/FacilitySignal/product/');
     assert.equal(p.ccn,ccn);assert.equal(p.event,row[1]);assert.equal(p.date,row[2]);assert.equal(Number(p.observation),row[0]);
     assert.equal(a[i+1][4],'');assert.equal(a[i+1][9],row[3]);
     assert.ok(!seen.has(row[0]));seen.add(row[0]);if(row[3]==='memo')memos++;
    }
   }
  }
 }
 assert.deepEqual([shards,identifiers,groupCount,seen.size,memos],[32,6239,113034,385312,143667]);
 console.log('32 pinned shards, 6,239 reported IDs, 113,034 groups, 385,312 exact observation links');
}
console.log('Linked export, legacy parity and negative controls passed');
