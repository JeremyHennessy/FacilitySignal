// Read-only national #737 actual-data replay. Input is the already allowlisted #732
// published Pages artifact, not raw storage. No network access, deployment or writes.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import vm from 'node:vm';
const [root,candidatePath]=process.argv.slice(2);
const sha=b=>createHash('sha256').update(b).digest('hex');
const candidate=readFileSync(candidatePath);
assert.equal(sha(candidate),'f0d506c21496d30c119ba3b28fc04eca66ae8224947584b90383a07d0cc79607');
const candidateText=candidate.toString('utf8');
const sourceFragments="const hptCandidateKey=pair=>pair.join(\":\");\nconst hptDisplayName=value=>value.trim().replace(/\\s+/g,\" \");\nfunction fiscalDate(v){if(typeof v!==\"string\"||!/^\\d{4}-\\d{2}-\\d{2}$/.test(v))return false;const d=new Date(v+\"T00:00:00Z\");return Number.isFinite(d.valueOf())&&d.toISOString().slice(0,10)===v}\nconst cmpActionPointers=Object.freeze({\n 5753:[\"TX\",\"25\",\"2023-04-19\"],\n 5755:[\"IL\",\"89\",\"2023-07-24\"],\n 5758:[\"TX\",\"334\",\"2024-12-19\"],\n 5761:[\"AR\",\"563\",\"2023-07-20\"],\n 5762:[\"TX\",\"697\",\"2024-12-19\"],\n 5763:[\"FL\",\"698\",\"2023-08-23\"],\n 5764:[\"TX\",\"1111\",\"2023-07-20\"],\n 5766:[\"CA\",\"1384\",\"2023-09-27\"],\n 5767:[\"AL\",\"1388\",\"2025-02-27\"],\n 5768:[\"NC\",\"1391\",\"2023-08-23\"],\n 5769:[\"PR\",\"1462\",\"2023-08-22\"],\n 5771:[\"NY\",\"1648\",\"2023-08-22\"],\n 5772:[\"PA\",\"1669\",\"2025-02-27\"],\n 5773:[\"NJ\",\"2553\",\"2025-02-24\"],\n 5775:[\"AR\",\"2621\",\"2025-05-13\"],\n 5777:[\"LA\",\"2692\",\"2025-05-13\"],\n 5778:[\"LA\",\"2757\",\"2025-03-17\"]\n});\nfunction cmpReferenceForExactAction(action,refs){\n const [ordinal,,caseId,label,,,jurisdiction,,,kind,day]=action;\n if(kind!==\"CMP Notice\"||!fiscalDate(day)||!Object.hasOwn(cmpActionPointers,ordinal))return null;\n const [state,pinnedCase,pinnedDay]=cmpActionPointers[ordinal];\n if(String(jurisdiction).trim().toUpperCase()!==state||caseId!==pinnedCase||day!==pinnedDay)return null;\n const hits=refs.filter(ref=>ref.actions.includes(ordinal));\n if(hits.length!==1)return null;\n const ref=hits[0];\n return ref.actions.length===1&&ref.day===day&&\n   hptDisplayName(ref.label).toLocaleLowerCase(\"en-US\")===hptDisplayName(label).toLocaleLowerCase(\"en-US\")?ref:null;\n}\nfunction hospitalDossierCmpEvidence(actions,r,refs){\n const key=hptCandidateKey([r.source,r.state,r.ccn]);\n return actions.filter(action=>action[9]===\"CMP Notice\"&&action[13].length===1&&hptCandidateKey(action[13][0])===key)\n  .map(action=>{\n   const ref=cmpReferenceForExactAction(action,refs);\n   return {action,ref:ref?.candidate&&hptCandidateKey(ref.candidate)===key?ref:null};\n  });\n}";
for(const piece of sourceFragments.split('\n').filter(Boolean))assert.ok(candidateText.includes(piece));
const run=vm.runInNewContext(sourceFragments+'\nhospitalDossierCmpEvidence');
const base='web';
const read=p=>readFileSync(join(root,p));
const json=(p, hash, length)=>{const b=read(join(base,p));assert.equal(sha(b),hash);if(length!==undefined)assert.equal(b.length,length);return JSON.parse(b);};
assert.equal(sha(read('regulatory-delivery.json')),'1c9c239867bb61218187232a3659fede56122a2fd52e24ee2a2983ce317a9b5d');
const h='cms-hpt-enforcement',c='cms-cmp-notice-index';
const m=json(h+'/manifest.json','75ca8a0f0a14998a4561424f10b9eb0c4cd24f2926bff39decf450ed9d545c2d');
const cm=json(c+'/manifest.json','a974759ad71c5e64ea3a448a63a6ea8eda6ad37b40d66acfcbb8e608704ca302');
const data=Object.entries(m.shards).flatMap(([st,p])=>{const x=json(h+'/shards/'+st+'.json',p.sha256,p.bytes);assert.equal(x.rows.length,p.rows);return x.rows;});
const z=cm.shards.notices, raw=json(c+'/shards/notices.json',z.sha256,z.bytes).rows;
assert.equal(raw.length,z.rows);
const refs=raw.flatMap(([ordinal,label,effective,review,x])=>x.map(([day,state,actions,candidate],j)=>({ordinal,label,effective,review,reference:j+1,day,state,actions,candidate})));
const key=p=>JSON.stringify(p), clean=t=>t.trim().split(/\s+/).join(' ').toLowerCase(), eq=(a,b)=>key(a)===key(b);
const candidates=new Map(data.flatMap(row=>row[13]).map(p=>[key(p),p]));
const actions=data.filter(row=>row[9]==='CMP Notice');
const sourceIds=new Set(data.map(row=>row[0]));assert.equal(sourceIds.size,13355);
const verifiedLinks=[],unlinked=[],absent=[];let assertions=0;
for(const p of candidates.values()){
 const [source,state,ccn]=p;
 const expected=actions.filter(a=>a[13].length===1&&eq(a[13][0],p)).map(a=>{
   const r=refs.filter(x=>x.actions[0]===a[0]&&x.actions.length===1&&eq(x.candidate,p)&&a[10]===x.day&&clean(x.label)===clean(a[3]));
   assert.ok(r.length<2);
   return [a[0],r.length?r[0].ordinal+'.'+r[0].reference:null];
 });
 const got=JSON.parse(JSON.stringify(run(data,{source,state,ccn},refs))).map(({action,ref})=>[action[0],ref&&ref.ordinal+'.'+ref.reference]);
 assert.deepEqual(got,expected);assertions++;
 if(!got.length)absent.push(p);
 for(const [ord,ref] of got)(ref?verifiedLinks:unlinked).push([p,ord,ref]);
}
assert.equal(verifiedLinks.length,1);
assert.deepEqual(verifiedLinks[0],[['hospital','AL','010138'],5767,'22.1']);
assert.equal(actions.length,29);assert.equal(refs.length,29);
assert.equal(refs.filter(x=>x.candidate).length,1);
const excludes=actions.filter(a=>a[13].length!==1);
console.log(JSON.stringify({assertions,rows:data.length,shards:Object.keys(m.shards).length,candidates:candidates.size,cmpActions:actions.length,linked:verifiedLinks,linkedDossiers:new Set(verifiedLinks.map(x=>key(x[0]))).size,unlinkedRows:unlinked.length,unlinkedDossiers:new Set(unlinked.map(x=>key(x[0]))).size,withoutAssignedCmp:absent.length,noAssociation:excludes.filter(x=>x[13].length===0).length,ambiguousAssociation:excludes.filter(x=>x[13].length>1).length,notices:raw.length,references:refs.length}));
