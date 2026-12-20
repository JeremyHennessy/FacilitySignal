import assert from 'node:assert/strict';
import fs from 'node:fs';
import {buildMqsaReviewPeriods as build} from './fda_mqsa_case_review_timeline_20261220.mjs';
const read = n=>JSON.parse(fs.readFileSync(new URL(n,import.meta.url),'utf8'));
const L=read('./fda_mqsa_notice_event_grain_20261220.json'),E=read('./fda_mqsa_explicit_event_identity_20261220.json');
let checks=0;
const eq=(a,b)=>{assert.deepEqual(a,b);++checks;};
const cases=[...L.cases,...E.add];
let count=0,days=0,multi=0;
for(const c of cases){
 const q={surface:'private_review',caseId:c.id};
 const v=build(L,E,q);
 eq(v.status,'historical_notice_timeline_review');
 eq(v.source,{issuer:'FDA',url:c.source,published:c.published});
 eq(v.cmsReviewKey,null);eq(v.currentCertification,'Not evaluated');eq(v.currentCompliance,'Not evaluated');
 eq(v.days.map(x=>x.date),[...new Set(c.events.map(x=>x[1]))].sort());
 for(const day of v.days){
  const original=c.events.filter(x=>x[1]===day.date);
  eq(day.events.map(x=>[x.id,day.date,x.type,x.actor]),original);
  eq(day.sameDayOrder,'not_established');
  eq(day.events.map(x=>x.mqsaId),original.map(x=>c.investigation_subjects?(x[0]==='certificate_revoked'?'247764':null):c.subject_mqsa_id));
  for(const e of day.events)eq(e.scope,c.investigation_subjects?(e.id==='certificate_revoked'?'explicit_reported_mqsa_subject':'notice'):'single_reported_mqsa_subject');
  count+=day.events.length;++days;if(day.events.length>1)multi++;
 }
 if(c.candidate_cms_key!==null)eq(build(L,E,{...q,reviewKey:c.candidate_cms_key}).cmsReviewKey,c.candidate_cms_key);
 eq(build(L,E,{...q,reviewKey:'AL:000001'}),{status:'no_dossier_association'});
 eq(build(L,E,{...q,surface:'public'}),{status:'not_admitted'});
 eq(build(L,E,{...q,eventId:'certificate_revoked'}),{status:'exact_case_required'});
}
eq([count,days,multi],[31,26,4]);
const tx={surface:'private_review',caseId:cases[0].id};
eq(build(L,{...E,add:[...E.add,cases[0]]},tx),{status:'ambiguous_case'});
eq(build(L,{...E,public_admission:true},tx),{status:'invalid_extension'});
eq(build(L,E,{...tx,caseId:cases[0].subject_mqsa_id}),{status:'case_not_found'});
const reordered=JSON.parse(JSON.stringify(L));reordered.cases[0].events.reverse();
eq(build(reordered,E,tx).days.map(x=>x.date),build(L,E,tx).days.map(x=>x.date));
const dup=JSON.parse(JSON.stringify(L));dup.cases[0].events.push(dup.cases[0].events[0]);
eq(build(dup,E,tx),{status:'invalid_ledger'});
console.log(`${checks} exact assertions; ${count} events across ${days} case-days with ${multi} same-date groups`);
