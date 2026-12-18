import fs from 'node:fs';
import assert from 'node:assert/strict';
const root=process.argv[3]||'published-clia', m=JSON.parse(fs.readFileSync(root+'/manifest.json'));
const api=new Function("document",fs.readFileSync(process.argv[2]||'product/product.js','utf8').split('window.addEventListener("hashchange"')[0]+';return {cliaExactRowRef,cliaEarlierTagRows,cliaEarlierTagExport};')({getElementById:()=>null});
let capped=0, max={rows:0};
for(const state of Object.keys(m.shards)) {
 const shard=JSON.parse(fs.readFileSync(root+'/shards/'+state+'.json')).rows;
 const labs=new Map();
 for(const row of shard){if(!labs.has(row[1]))labs.set(row[1],[]);labs.get(row[1]).push(row);}
 for(const lr of labs.values()){
  const g=new Map();
  for(const row of lr){const k=JSON.stringify(row.slice(2,4));if(!g.has(k))g.set(k,[]);g.get(k).push(row);}
  for(const rows of g.values()){
   const anchor=api.cliaExactRowRef(rows[0]);const older=api.cliaEarlierTagRows(lr,anchor,rows);
   const limit=12;
   if(older.length<=limit)continue;
   capped++;
   const csv=api.cliaEarlierTagExport(m,anchor,older);
   assert.equal(csv.length-1,older.length);
   assert.deepEqual(csv.slice(1).map(v=>v[5]),older.map(v=>v[0]));
   assert.ok(older.slice(limit).every(v=>api.cliaExactRowRef(v)));
   if(older.length>max.rows)max={rows:older.length,state,event:anchor.event,date:anchor.date,lab:anchor.clia};
  }
 }
}
assert.equal(capped,165);
assert.equal(max.rows,51);
console.log(JSON.stringify({capped,max}));
