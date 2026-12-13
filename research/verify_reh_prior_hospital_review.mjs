import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {priorRehHospitalSupplement,renderPriorRehHospitalQcor} from './reh_prior_survey_review.mjs';

const src='0827c681005f3fe61b5e46f6448c3128456b5a7b25b0318738ab764d418c4eec',capture='2026-11-25T19:05:37.859410+00:00';
const state='KS',pa='010002',pb='17A003';
const prior={status:'verified',state,approvalDate:'2026-04-13',predecessors:[{ccn:pa,groupCount:0},{ccn:pb,groupCount:0}]};
const row=(o,event,date,kind)=>[o,event,date,'Complaint','A0000',null,'Memo',kind,'Short Term','7'];
const rows=[
 row(100,'AAA002','2026-04-12','tag'),row(101,'AAA001','2026-04-12','memo'),
 row(98,'AAA002','2026-04-12','tag'),row(97,'AAA003','2026-04-08','memo'),
 row(96,'AAA004','2026-04-13','tag'),row(95,'AAA005','2026-04-14','tag'),
 row(92,'AAA006',null,'memo'),row(91,'','2026-04-09','tag')
];
const manifest={source:{source_id:'FS-020',source_sha256:src,source_capture:capture}};
const scoped=(ccn,s,record)=>({ccn,state:s,manifest,record});
const calls=[];
const good=async(ccn,s,signal)=>{calls.push([ccn,s,signal?.aborted]);return scoped(ccn,s,ccn===pa?{rows}:null)};
const out=(input,reader=good,signal)=>priorRehHospitalSupplement({priorModel:input,readHospitalQcor:reader,signal});
const base=await out(prior),[a,b]=base.results;
assert.deepEqual(calls.map(x=>x.slice(0,2)),[[pa,'KS'],[pb,'KS']]);
assert.deepEqual([a.earlier,a.memo,a.tagged,a.groupCount,a.undated,a.ungrouped,a.notEarlier],[5,2,3,3,1,1,2]);
assert.deepEqual(a.latest.map(x=>[x.event,x.ordinal,x.tag]),[['AAA001',101,0],['AAA002',98,2]]);
assert.deepEqual([b.earlier,b.groupCount,b.status],[0,0,'verified']);
assert.equal(a.latest[1].href,'#hospital-finding?ccn=010002&state=KS&ordinal=98&qcor_view=survey');
calls.length=0;
assert.equal(await out({...prior,status:'unavailable'}),null);
assert.equal(await out({...prior,predecessors:[{ccn:pa,groupCount:1}]}),null);
assert.equal(await out({...prior,predecessors:[{ccn:pa}]}),null);
assert.equal(await out({...prior,predecessors:[{ccn:pa,groupCount:0},{ccn:pa,groupCount:0}]}),null);
assert.equal(await out({...prior,predecessors:Array.from({length:8},(_,i)=>({ccn:'00000'+i,groupCount:0}))}),null);
assert.equal(await out({...prior,state:'Kansas'}),null);
const already=new AbortController();already.abort();
assert.equal(await out(prior,good,already.signal),null);
assert.deepEqual(calls,[]);
const mid=new AbortController();
assert.equal(await out(prior,async(ccn,s)=>{mid.abort();return scoped(ccn,s,{rows})},mid.signal),null);
const one={...prior,predecessors:[{ccn:pa,groupCount:0}]};
for(const read of [
 async()=>{throw Error('unavailable')},
 async(ccn)=>scoped(ccn,'NE',{rows}),
 async(_,s)=>scoped(pb,s,{rows}),
 async(ccn,s)=>({...scoped(ccn,s,{rows}),manifest:{source:{...manifest.source,source_id:'FS-023'}}}),
 async(ccn,s)=>({...scoped(ccn,s,{rows}),manifest:{source:{...manifest.source,source_capture:'changed'}}}),
 async(ccn,s)=>scoped(ccn,s,{rows:[...rows,rows[0]]}),
 async(ccn,s)=>scoped(ccn,s,{rows:[...rows,row(0,'AAA000','2026-04-12','tag')]}),
 async(ccn,s)=>scoped(ccn,s,{rows:[...rows,row(999,'AAA000','2026-04-12','not qualified')]})
]) assert.deepEqual((await out(one,read)).results,[{ccn:pa,status:'unavailable'}]);
class E {constructor(tag){this.tag=tag;this.children=[];this.textContent='';this.attrs={}}
 setAttribute(k,v){this.attrs[k]=v} append(...nodes){this.children.push(...nodes)}}
const dom={createElement:t=>new E(t)};
const elements=x=>[x,...x.children.flatMap(elements)];
const r=elements(renderPriorRehHospitalQcor(dom,base)),links=r.filter(x=>x.tag==='a');
assert.equal(links.length,2);
assert.equal(links[0].attrs.href,'#hospital-finding?ccn=010002&state=KS&ordinal=101&qcor_view=survey');
assert.match(links[0].textContent,/memo only$/);
assert.ok(r.some(x=>x.textContent.includes('no reported survey key')));
assert.ok(r.some(x=>x.textContent.includes('not have a valid date')));
assert.ok(r.some(x=>x.textContent.includes('does not mean there were no inspections')));
assert.equal(renderPriorRehHospitalQcor(dom,null),null);

// Read already-admitted public KS shard, not the enrollment or financial data estate.
const mr=readFileSync(process.argv[2]||new URL('../web/cms-qcor-hospital/manifest.json',import.meta.url));
const kr=readFileSync(process.argv[3]||new URL('../web/cms-qcor-hospital/shards/KS-6.json',import.meta.url));
const digest=b=>createHash('sha256').update(b).digest('hex');
assert.equal(digest(mr),'abf49ff108e06e7444fe8184d7137586866ee6e8f75e9a91a8f418a8cdfb149d');
const mp=JSON.parse(mr);assert.equal(digest(kr),mp.shards['KS-6'].sha256);
const shard=JSON.parse(kr);assert.equal(shard.bucket,'KS-6');assert.equal(shard.source_sha256,src);
const [ks]=(await out({...prior,approvalDate:'2023-10-04',predecessors:[{ccn:'170150',groupCount:0}]},
 async (ccn,s)=>({ccn,state:s,manifest:mp,record:shard.records[ccn]??null}))).results;
assert.deepEqual([ks.groupCount,ks.earlier,ks.memo,ks.latest[0].ordinal,ks.latest[0].event,ks.latest[0].tag],
 [10,53,9,97467,'2N2I11',0]);
assert.equal(ks.latest[0].href,'#hospital-finding?ccn=170150&state=KS&ordinal=97467&qcor_view=survey');
console.log('PASS: separate historical-source scope, typed exact links, unknowns, cancellation, latest ties and pinned Kansas source.');
