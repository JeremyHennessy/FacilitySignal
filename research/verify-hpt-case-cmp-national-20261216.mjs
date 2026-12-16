// Read-only exact national case/CMP replay of the sealed FacilitySignal #732 Pages artifact.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import vm from 'node:vm';
const [root]=process.argv.slice(2);
const sha=b=>createHash('sha256').update(b).digest('hex');
const read=p=>readFileSync(join(root,p));
const verified=(p,digest,size)=>{const b=read(p);assert.equal(sha(b),digest,p);if(size!==undefined)assert.equal(b.length,size,p);return b};
const j=(p,digest,size)=>JSON.parse(verified(p,digest,size));
verified('regulatory-delivery.json','1c9c239867bb61218187232a3659fede56122a2fd52e24ee2a2983ce317a9b5d');
const js=verified('product/product.js','6a1e9be2acf0c0aaddb762b5e48d36a6d5714b39f094afd063252665a884c280').toString();
const extract=(from,to)=>{const i=js.indexOf(from),k=js.indexOf(to,i+from.length);assert.ok(i>=0&&k>i,from);return js.slice(i,k);};
const candidate=vm.runInNewContext([
 extract('const hptDisplayName=',';\n')+';',
 extract('function fiscalDate(v){','\n'),
 extract('const cmpActionPointers=','async function appendHptCaseCmpEvidence'),
 'hptCaseCmpRows'
].join('\n'));
const h='web/cms-hpt-enforcement', c='web/cms-cmp-notice-index';
const m=j(h+'/manifest.json','75ca8a0f0a14998a4561424f10b9eb0c4cd24f2926bff39decf450ed9d545c2d');
const cm=j(c+'/manifest.json','a974759ad71c5e64ea3a448a63a6ea8eda6ad37b40d66acfcbb8e608704ca302');
const clean=v=>String(v).trim().split(/\s+/).join(' ').toLowerCase();
const refp=cm.shards.notices, notices=j(c+'/shards/notices.json',refp.sha256,refp.bytes).rows;
assert.equal(notices.length,28);
const refs=notices.flatMap(([ordinal,label,effective,review,r])=>r.map(([day,state,actions,candidate],i)=>({ordinal,label,effective,review,day,state,actions,candidate,reference:i+1})));
assert.equal(refs.length,29);
const groups=[], ids=new Set(), linked=[], unlinked=[];
const compare=(got,expected)=>assert.deepEqual(JSON.parse(JSON.stringify(got)).map(e=>[e.action[0],e.ref?e.ref.ordinal+'.'+e.ref.reference:null]),expected);
let negative=0, rawRows=0;
for(const [state,p] of Object.entries(m.shards)){
 const rows=j(h+'/shards/'+state+'.json',p.sha256,p.bytes).rows;
 assert.equal(rows.length,p.rows);
 const cases=new Map();
 for(const row of rows){assert.ok(!ids.has(row[0]));ids.add(row[0]);rawRows++;assert.equal(row[6].trim().toUpperCase(),state);if(!cases.has(row[2]))cases.set(row[2],[]);cases.get(row[2]).push(row);}
 for(const [caseId,rr] of cases){
  if(!caseId)continue;
  groups.push([state,caseId]);
  const exp=rr.filter(a=>a[9]==='CMP Notice').map(a=>{
   const owners=refs.filter(r=>r.actions.includes(a[0]));
   const ok=owners.length===1&&owners[0].actions.length===1&&owners[0].day===a[10]&&clean(owners[0].label)===clean(a[3]);
   const id=ok?owners[0].ordinal+'.'+owners[0].reference:null;
   (ok?linked:unlinked).push([state,caseId,a[0],id]);
   return[a[0],id];
  });
  compare(candidate(rows,state,caseId,refs),exp);
  if(exp.some(x=>x[1])){
   // Check single-case mismatch, state mismatch, missing/duplicate/source-mismatched ref.
   const row=rr.find(a=>a[0]===exp.find(x=>x[1])[0]), hit=refs.find(r=>r.actions.includes(row[0]));
   const malformed={...hit,label:'Other hospital'};
   for(const [stateArg,caseArg,rt,expected] of [
      [state,caseId+'X',[hit],[]],['XX',caseId,[hit],[]],
      [state,caseId,[],[[row[0],null]]],[state,caseId,[hit,hit],[[row[0],null]]],
      [state,caseId,[malformed],[[row[0],null]]],
      [state,caseId,[{...hit,day:'1999-01-01'}],[[row[0],null]]],
      [state,caseId,[{...hit,actions:[row[0],999999]}],[[row[0],null]]]
     ]){compare(candidate([row],stateArg,caseArg,rt),expected);negative++}
  }
 }
}
assert.equal(rawRows,13355);
assert.equal(linked.length+unlinked.length,29);
assert.ok(linked.some(a=>JSON.stringify(a)===JSON.stringify(['AL','1388',5767,'22.1'])));
console.log(JSON.stringify({rawRows,roots:Object.keys(m.shards).length,caseViews:groups.length,linked:linked.length,unlinked:unlinked.length,negative,examples:linked.slice(0,8)}));
