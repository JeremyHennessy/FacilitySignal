import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {makeMqsaReview} from './fda_mqsa_dossier_review_projection_20261220.mjs';
const input=JSON.parse(readFileSync(new URL('./fda_mqsa_notice_event_grain_20261220.json',import.meta.url),'utf8'));
const L=input,tx=L.cases[0],nj=L.cases[1];
function read(c,e,reviewKey){return makeMqsaReview(L,{surface:'private_review',reviewKey,caseId:c.id,eventId:e})}
let checks=0; const eq=(a,b)=>{assert.deepEqual(a,b);checks++};
for(const c of L.cases)for(const source of c.events){
 const [id,date,type,actor]=source;
 const v=read(c,id,c===tx?'TX:451359':undefined);
 eq(v.status,'historical_notice_review');eq(v.sourceUrl,c.source);
 eq(v.published,c.published);eq(v.currentCertification,'Not evaluated');eq(v.currentCompliance,'Not evaluated');
 eq(v.event,{id,date,type,actor,scope:c===tx?'single_reported_mqsa_subject':'notice',mqsaId:c===tx?'194290':null});
 eq(v.cmsReviewKey,c===tx?'TX:451359':null);
}
const njv=read(nj,'certificate_revoked');
eq(njv.subjects.map(x=>x.reportedMqsaId),['242249','245768','247764',null]);
eq(read(tx,'suspension_rescinded').association,'No CMS identity asserted in this view');
eq(read(tx,'suspension_rescinded','TX:451359').association,'Unverified name and address match to the CMS directory');
for(const k of ['NJ:451359','TX:194290','TX:0451359',null])eq(read(tx,'violation',k).status,'no_dossier_association');
eq(read(nj,'certificate_revoked','TX:451359').status,'no_dossier_association');
eq(read(nj,'revoked').status,'event_not_found');eq(read(tx,'2020-09-29').status,'event_not_found');
const q={surface:'private_review',caseId:tx.id,eventId:'violation'};
eq(makeMqsaReview(L,{...q,caseId:'fda-mqsa:194290:2021-01-20'}).status,'case_not_found');
eq(makeMqsaReview(L,{...q,eventId:null}).status,'exact_selection_required');
eq(makeMqsaReview(L,{...q,surface:'public'}).status,'not_admitted');
eq(makeMqsaReview({...L,public_admission:true},{...q,surface:'public'}).status,'not_admitted');
function corrupt(f){const x=JSON.parse(JSON.stringify(L));f(x);eq(makeMqsaReview(x,q).status,'invalid_ledger');}
corrupt(x=>x.cases.push(x.cases[0]));
corrupt(x=>x.cases[0].events.push(x.cases[0].events[0]));
corrupt(x=>x.cases[0].source='https://www.fda.gov.example.test/unsafe');
corrupt(x=>x.cases[0].source+='?unverified=true');
corrupt(x=>x.cases[0].events[0][1]='2020-02-30');
corrupt(x=>x.cases[0].events[0][1]='2021-01-22');
corrupt(x=>x.cases[1].investigation_subjects[3].mqsa_id='247764');
corrupt(x=>x.cases[1].candidate_cms_key='NJ:247764');
corrupt(x=>x.verified_current_certification=true);corrupt(x=>x.public_admission=true);
console.log(`${checks} exact projection assertions passed`);
