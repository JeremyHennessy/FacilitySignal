import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import vm from 'node:vm';
const read=p=>readFileSync(p,'utf8'), j=p=>JSON.parse(read(p)), hash=s=>createHash('sha256').update(s).digest('hex');
const code=read('product/product.js'), cmp=j('web/cms-cmp-notice-index/manifest.json'), shard=read('web/cms-cmp-notice-index/shards/notices.json');
assert.equal(hash(shard),cmp.shards.notices.sha256);
const hpt=j('web/cms-hpt-enforcement/manifest.json'), hptSource=hpt.source.source_sha256, cmpSource=cmp.source.source_sha256;
const refs=JSON.parse(shard).rows.flatMap(([ordinal,label,_e,_r,rs])=>rs.map(([day,_s,actions],i)=>({ordinal,label,day,actions,reference:i+1})));
const section=(start,end)=>code.slice(code.indexOf(start),code.indexOf(end,code.indexOf(start)));
const src=section('const cmpActionPointers=','function cmpActionCell(')
 +section('function cmpReferencePath(', 'function cmpReferenceLink(')
 +section('function cmpReferenceForExactAction(', 'async function appendExactCmpReturn(')
 +';({cmpReferenceForExactAction,cmpReferencePath,cmpExactHptHref,cmpActionPointers})';
const route=(path,p)=>'#'+path+'?'+new URLSearchParams(p),baseline={manifest:{jurisdictions:Object.keys(hpt.shards)}};
const f=vm.runInNewContext(src,{cmpSource,hptSource,route,baseline,hptDisplayName:x=>x.trim().replace(/\s+/g,' '),fiscalDate:x=>/^\d{4}-\d{2}-\d{2}$/.test(x??'')});
let selected=0, negatives=0;const cache=new Map();
for(const ref of refs){
 if(!ref.actions.length){assert.equal(f.cmpExactHptHref(ref),'');continue;}
 const n=ref.actions[0],[state,caseId,day]=f.cmpActionPointers[n];
 if(!cache.has(state)){
  const data=read('web/cms-hpt-enforcement/shards/'+state+'.json');
  assert.equal(hash(data),hpt.shards[state].sha256);
  const s=JSON.parse(data);assert.equal(s.source_sha256,hptSource);assert.equal(s.state,state);cache.set(state,s.rows);
 }
 const r=cache.get(state).filter(a=>a[0]===n);
 assert.equal(r.length,1);const a=r[0];assert.equal(a[2],caseId);assert.equal(a[9],'CMP Notice');assert.equal(a[10],day);
 assert.equal(f.cmpReferenceForExactAction(a,refs),ref);
 assert.equal(f.cmpReferencePath(ref),'#cmp-notice?'+new URLSearchParams({row:ref.ordinal,ref:ref.reference,edition:cmpSource}));
 const q=new URLSearchParams(f.cmpExactHptHref(ref).split('?')[1]);
 assert.deepEqual([...q.entries()],Object.entries({state,case:caseId,ordinal:String(n),edition:hptSource}));
 for(const [slot,value] of [[0,13355],[2,'9999'],[3,'Different hospital'],[6,'ZZ'],[9,'Warning Notice'],[10,'1900-01-01']]){
  let changed=[...a];changed[slot]=value;
  assert.equal(f.cmpReferenceForExactAction(changed,refs),null);negatives++;
 }
 for(const bad of [refs.filter(x=>x!==ref),[...refs,{...ref}],[...refs.filter(x=>x!==ref),{...ref,actions:[n,n]}]]){
  assert.equal(f.cmpReferenceForExactAction(a,bad),null);negatives++;
 }
 selected++;
}
assert.equal(selected,17);assert.equal(refs.length-selected,12);
console.log(JSON.stringify({round_trips:selected,no_action:12,negative_controls:negatives,pinned_state_shards:cache.size}));
