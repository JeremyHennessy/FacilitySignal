import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {readMqsaHistoricalEvent} from './fda_mqsa_explicit_event_identity_20261220.mjs';
const json=(f)=>JSON.parse(readFileSync(new URL(f,import.meta.url),'utf8'));
const L=json('./fda_mqsa_notice_event_grain_20261220.json'), E=json('./fda_mqsa_explicit_event_identity_20261220.json');
const cmsBytes=readFileSync(process.argv[2]);
assert.equal(createHash('sha1').update(`blob ${cmsBytes.length}\0`).update(cmsBytes).digest('hex'),E.cms_blob);
const rows=JSON.parse(cmsBytes).records;
run(L,E,rows,readMqsaHistoricalEvent,assert,console);
function run(L,E,rows,read,assert,console){
 let checks=0;const eq=(x,y)=>{assert.deepEqual(x,y);checks++};
 eq(rows.length,5435);
 const norm=x=>x.toUpperCase().replaceAll('.','').trim().replace(/\s+/g,' ');
 const addr=x=>norm(x).replace(/\bSW\b/g,'SOUTHWEST').replace(/\b(\d+)TH\b/g,'$1');
 const expected=['NE:281362','MO:261330','TX:450565'];
 for(let j=0;j<E.add.length;j++){
  const c=E.add[j],s=c.reported,matched=rows.filter(x=>x.state===s.state&&x.zip===s.zip&&norm(x.name)===norm(s.name));
  eq(matched.length,1);const x=matched[0];eq(x.state+':'+x.ccn,expected[j]);
  eq(norm(x.address)===norm(s.address),j===0);eq(addr(x.address)===addr(s.address),j!==1);
  for(const e of c.events){
   const q={surface:'private_review',caseId:c.id,eventId:e[0]};
   const v=read(L,E,q);
   eq(v.status,'historical_notice_review');eq(v.event.date,e[1]);eq(v.event.actor,e[3]);eq(v.published,c.published);
   eq(v.currentCertification,'Not evaluated');eq(v.cmsReviewKey,null);
   const w=read(L,E,{...q,reviewKey:expected[j]});eq(w.status,j===0?'historical_notice_review':'no_dossier_association');
  }
 }
 const q={surface:'private_review',caseId:'fda-mqsa:247764:2023-02-07',eventId:'certificate_revoked'};
 const v=read(L,E,q);eq(v.event.mqsaId,'247764');eq(v.event.scope,'explicit_reported_mqsa_subject');eq(v.cmsReviewKey,null);
 for(const eventId of ['investigate_location','accreditation_revoked','certificate_notice','intent']){
   eq(read(L,E,{...q,eventId}).event.mqsaId,null);
   eq(read(L,E,{...q,eventId}).event.scope,'notice');
 }
 eq(read(L,E,{...q,reviewKey:'NJ:247764'}).status,'no_dossier_association');
 eq(read(L,E,{...q,surface:'public'}).status,'not_admitted');
 const a=E.explicit_subjects[0];
 for(const delta of [{mqsaId:'999999'},{eventId:'2023-01-04'},{basis:''},{caseId:E.add[0].id}])
   eq(read(L,{...E,explicit_subjects:[{...a,...delta}]},q).status,'invalid_explicit_subject');
 eq(read(L,{...E,explicit_subjects:[a,a]},q).status,'invalid_explicit_subject');
 eq(read(L,{...E,public_admission:true},q).status,'invalid_extension');
 console.log(`${checks} exact review checks passed`);
}
