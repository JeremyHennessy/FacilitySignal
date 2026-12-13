import assert from 'node:assert/strict';
import {priorRehCahModel,renderPriorRehCah} from './reh_prior_survey_review.mjs';
import fs from 'node:fs';
import crypto from 'node:crypto';
import vm from 'node:vm';
const productPath=process.argv[2]||new URL('../product/product.js',import.meta.url);
const product=fs.readFileSync(productPath,'utf8');
assert.equal(crypto.createHash('sha256').update(product).digest('hex'),
 '4cc5719816d3b8eecaa5c1130d698eed991a5f39295669c617d0e13dda057999');
const lines=product.split('\n');
const start=lines.findIndex(x=>x.startsWith('const cahSurveyKeys='));
const end=lines.findIndex(x=>x.startsWith('function cahSurveyRowRef'));
assert.ok(start>0&&end>start);
const {cahSurveyRef,cahSource}=vm.runInNewContext([
 lines.find(x=>x.startsWith('function fiscalDate(')),
 lines.find(x=>x.startsWith('const cahPin=')),
 lines.slice(start,end).join('\n'),
 '({cahSurveyRef,cahSource})'
].join('\n'));
const version='verification-version';
const current={source:'hospital',state:'MN',ccn:'990001'};
const mk=(i,ccn,event,d,kind='nonmemo_tag',state='MN',stateKind='qualified_postal_code')=>[i,ccn,event,d,state,stateKind,'standard','recognized_literal','C0000',kind,'recognized_literal',kind,'unlinked',''];
const enroll={state:'MN',ccn:'990001',type:'00-24',version,earliestApproved:'2026-04-13',previousCcns:['99X002','990003']};
const rows=[
 mk(1,'99X002','ABC001','2026-04-12','memo'), mk(2,'99X002','ABC002','2026-04-12'),
 mk(3,'99X002','ABC002','2026-04-12'),mk(4,'99X002','ABC003','2025-09-30'),
 mk(5,'99X002','ABC004','2026-04-13'),mk(6,'99X002','ABC005','2026-04-14'),
 mk(7,'99X002','ABC006','2026-04-12','memo','WI'),
 mk(8,'990001','ABC007','2026-04-12'),mk(9,'99X002','ABC008','2026-04-12','memo','MN','unknown')
];
const args={facility:current,enrollment:enroll,enrollmentVersion:version,cahPack:{state:'MN',source_sha256:cahSource,rows},cahSource,nativeSurveyRef:cahSurveyRef};
const out = patch=>priorRehCahModel({...args,...patch});
const base=out({}), [a,b]=base.predecessors;
assert.deepEqual([a.observations,a.groupCount,a.memo,a.tag],[4,3,1,3]);
assert.deepEqual(a.latest.map(x=>[x.event,x.memo,x.tag]),[['ABC001',1,0],['ABC002',0,2]]);
assert.deepEqual([b.ccn,b.observations,b.latest.length],['990003',0,0]);
assert.equal(out({facility:{...current,source:'nursing'}}),null);
assert.equal(out({facility:{...current,state:'WI'}}),null);
assert.equal(out({enrollment:{...enroll,ccn:'990004'}}),null);
assert.equal(out({enrollment:{...enroll,version:'wrong'}}),null);
assert.equal(out({enrollment:{...enroll,type:'00-09'}}),null);
assert.equal(out({enrollment:{...enroll,previousCcns:[990002]}}),null);
assert.equal(out({enrollment:{...enroll,previousCcns:['99X002','99X002']}}),null);
assert.equal(out({enrollment:{...enroll,previousCcns:['990001']}}),null);
assert.equal(out({enrollment:{...enroll,earliestApproved:'2026-02-30'}}),null);
assert.equal(out({enrollment:{...enroll,earliestApproved:'',previousCcns:[]}}).status,'publisher-unreported');
assert.equal(out({enrollment:{...enroll,earliestApproved:''}}),null);
const leading=out({facility:{...current,ccn:'010001'},enrollment:{...enroll,ccn:'010001',previousCcns:['010002']},
 cahPack:{...args.cahPack,rows:[mk(11,'010002','ABC010','2026-04-12')]}});
assert.match(leading.predecessors[0].latest[0].href,/ccn=010002&/);

assert.equal(out({cahPack:{...args.cahPack,source_sha256:'0'.repeat(64)}}).status,'unavailable');
assert.equal(out({cahPack:{...args.cahPack,state:'WI'}}).status,'unavailable');
assert.equal(out({cahPack:null}).status,'unavailable');
assert.equal(out({nativeSurveyRef:null}).status,'unavailable');
assert.equal(out({cahPack:{...args.cahPack,rows:[...rows,rows[0]]}}).status,'unavailable');
assert.equal(out({cahPack:{...args.cahPack,rows:[...rows,mk(10,'99X002','ABC009','2026-04-11','unknown')]}}).status,'unavailable');
assert.equal(out({cahPack:{...args.cahPack,rows:[...rows,mk(10,'99X002','ABC009','2026-04-31')]}}).status,'unavailable');
assert.equal(out({cahPack:{...args.cahPack,rows:[...rows,mk(10,'99X002','ABC0_9','2026-04-11')]}}).status,'unavailable');
for (const event of a.latest) assert.deepEqual(JSON.parse(JSON.stringify(cahSurveyRef(new URLSearchParams(event.href.split('?')[1])))),
 {state:'MN',ccn:'99X002',event:event.event,date:'2026-04-12',edition:cahSource});
class Element{constructor(tag){this.tag=tag;this.children=[];this.attributes={};this.textContent='';}
 setAttribute(k,v){this.attributes[k]=v;} append(...els){this.children.push(...els);}
}
const gather=(el)=>[el,...el.children.flatMap(gather)];
const document={createElement:tag=>new Element(tag)};
const panel=renderPriorRehCah(document,base);
const links=gather(panel).filter(x=>x.tag==='a');
assert.equal(links.length,2);assert.match(links[0].textContent,/memo only$/);
assert.ok(gather(panel).some(x=>x.textContent.includes('does not mean there were no inspections')));
assert.ok(gather(panel).some(x=>x.textContent.includes('not a certification effective date')));
assert.equal(renderPriorRehCah(document,null),null);
assert.equal(gather(renderPriorRehCah(document,out({cahPack:null}))).filter(x=>x.tag==='a').length,0);
assert.match(gather(renderPriorRehCah(document,out({enrollment:{...enroll,earliestApproved:'',previousCcns:[]}})))[2].textContent,/did not report/);
{
 const path=process.argv[3]||new URL('../web/cms-qcor-cah/shards/WA.json',import.meta.url);
 const wa=JSON.parse(fs.readFileSync(path));const ci={source:'hospital',state:'WA',ccn:'500779'};
 const model=out({facility:ci,enrollment:{...enroll,...ci,previousCcns:['501311'],earliestApproved:'2026-03-10'},cahPack:wa});
 const hit=model.predecessors[0];
 assert.deepEqual([hit.groupCount,hit.observations,hit.memo,hit.latest[0].event,hit.latest[0].tag],[15,122,12,'4WC911',0]);
}
console.log('PASS: strict source, identity, dates, ties, alphanumeric IDs, memo, unavailable and actual WA replay.');
