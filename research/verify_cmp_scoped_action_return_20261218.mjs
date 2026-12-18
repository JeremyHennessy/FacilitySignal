import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createHash} from 'node:crypto';
const path=(i,f)=>process.argv[i]??f;
const bytes=(p,d)=>{const b=fs.readFileSync(p);assert.equal(createHash('sha256').update(b).digest('hex'),d);return JSON.parse(b)};
const cmp=bytes(path(3,'web/cms-cmp-notice-index/shards/notices.json'),'0d156629d19eda52b62117a0a89cf813bb8e7dd976a4e2eaeb7387d9ef55fa4d');
const al=bytes(path(4,'web/cms-hpt-enforcement/shards/AL.json'),'5493f88d3b5a682d9ed6d4f69442183c0b05abc4b4bd29a5cef24e186674ef24');
const js=fs.readFileSync(path(2,'product/product.js'),'utf8');
const part=(start,end)=>{const i=js.indexOf(start),j=js.indexOf(end,i+start.length);assert.ok(i>=0&&j>i,start);return js.slice(i,j);};
const run=new Function('refs','action','assert',`
const need=(a,b)=>{if(!a)throw Error(b)};
`+
part("function route(","function parse(")+
part("const hptPin=","function hptNotice(")+
part("const cmpPin=","function cmpActionCell(")+
part("const cmpReferenceParams=","function hospitalDossierCmpEvidence(")+
part("function cmpScopedNoticeReturn(","async function appendExactCmpReturn(")+
part("function cmpReferenceRequest(","const cmpCsvHeader=")+
part("function fiscalDate(","async function")+
`
const baseline={manifest:{jurisdictions:[...new Set(Object.values(cmpActionPointers).map(x=>x[0]))]}};
const scopes=[{q:"Hill Hospital",year:"2025",association:"single"},{q:"A & B + é 東京",doc:"pdf_path_qualified",association:"directory"},{q:"x".repeat(100),year:"2026"}];
let scoped=0,rejected=0,plain=0;
for(const ref of refs){
 const legacy=cmpExactHptHref(ref);
 if(!ref.actions.length){assert.equal(legacy,"");assert.equal(cmpExactHptHref(ref,scopes[0]),"");continue;}
 const direct=hptExactActionSelection(legacy);
 assert.equal(direct.notice,null);assert.equal(direct.ordinal,ref.actions[0]);plain++;
 for(const scope of scopes){
  const expected=cmpReferencePath(ref,scope),next=cmpExactHptHref(ref,scope);
  const raw=hptExactActionSelection(next);
  assert.deepEqual({...raw,notice:null},direct);
  assert.equal(cmpScopedNoticeReturn(ref,raw.notice),expected);scoped++;
  const other=refs.find(x=>x.ordinal!==ref.ordinal);
  for(const bad of [expected+"&q=again",cmpReferencePath(other,scope),expected.replace(/edition=[0-9a-f]+/,"edition="+"0".repeat(64)),"https://example.invalid/#cmp-notice?row=22",expected+"&x=1",cmpReferencePath(ref),expected.replace("#cmp-notice?","//example.invalid/?")]){
   assert.equal(cmpScopedNoticeReturn(ref,bad),"");rejected++;
  }
  assert.throws(()=>hptExactActionSelection(next+"&notice=extra"));rejected++;
 }
}
const hill=cmpReferenceForExactAction(action,refs);assert.equal(hill.ordinal,22);assert.equal(hill.reference,1);
assert.equal(cmpReferenceForExactAction(action.map((x,i)=>i===10?"2025-02-28":x),refs),null);
return {plain,scoped,rejected,hill:hill.ordinal+'.'+hill.reference,action:action[0],unlinked:refs.length-plain};
`);
const rows=cmp.rows.flatMap((r)=>r[4].map((x,i)=>({ordinal:r[0],label:r[1],reference:i+1,day:x[0],state:x[1],actions:x[2]})));
const result=run(rows,al.rows.find(r=>r[0]===5767),assert);
assert.deepEqual(result,{plain:17,scoped:51,rejected:408,hill:'22.1',action:5767,unlinked:12});
console.log(JSON.stringify(result));
