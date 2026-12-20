import assert from 'node:assert/strict';
import fs from 'node:fs';
import {buildMqsaCaseReviewCsv as build} from './fda_mqsa_case_review_csv_20261220.mjs';
const load = n=>JSON.parse(fs.readFileSync(new URL(n,import.meta.url),'utf8'));
const L=load('./fda_mqsa_notice_event_grain_20261220.json'),E=load('./fda_mqsa_explicit_event_identity_20261220.json');
run(L,E,build,assert,console);
function run(L,E,build,assert,console){
 let checks=0;const eq=(a,b)=>{assert.deepEqual(a,b);checks++;};
 function decode(s){
  const result=[];let row=[],field='',quoted=false;
  for(let i=0;i<s.length;i++){
   const c=s[i];
   if(c==='"'){if(quoted&&s[i+1]==='"'){field+='"';i++;}else quoted=!quoted;}
   else if(!quoted&&c===','){row.push(field);field='';}
   else if(!quoted&&c==='\r'&&s[i+1]==='\n'){row.push(field);result.push(row);row=[];field='';i++;}
   else field+=c;
  }eq([row,field,quoted],[[],'',false]);return result;
 }
 const req = (c,eventId,reviewKey)=>({surface:'private_review',caseId:c.id,...(eventId===undefined?{}:{eventId}),...(reviewKey===undefined?{}:{reviewKey})});
 for(const c of [...L.cases,...E.add]){
  const exportResult=build(L,E,req(c,undefined,c.candidate_cms_key??undefined));
  eq(exportResult.status,'historical_review_csv');eq(exportResult.rowCount,c.events.length);
  const table=decode(exportResult.csv),[h,...rs]=table;
  eq(h.length,14);eq(rs.length,c.events.length);
  for(const [ix,r] of rs.entries()){
   const [id,date,type,actor]=c.events[ix],explicit=c.investigation_subjects&&id==='certificate_revoked';
   eq(r.length,14);eq(r.slice(0,6),[c.id,id,c.published,date,type,actor]);eq(r[9],c.candidate_cms_key??'');
   eq(r.slice(11),['Not evaluated','Not evaluated',c.source]);eq(r[7],c.investigation_subjects?(explicit?'247764':''):c.subject_mqsa_id);
   if(explicit)eq(r[6],'explicit_reported_mqsa_subject');
   const one=build(L,E,req(c,id,c.candidate_cms_key??undefined));eq(one.rowCount,1);eq(decode(one.csv)[1],r);
  }
 }
 const tx=L.cases[0],nj=L.cases[1];
 for(const [q,status] of [[req(tx,'2020-12-10'),'event_not_found'],[req(tx,undefined,'TX:194290'),'no_dossier_association'],[req(nj,undefined,'NJ:247764'),'no_dossier_association'],[{surface:'private_review'},'exact_selection_required'],[{...req(tx),surface:'public'},'not_admitted']])
   eq(build(L,E,q),{status});
 const dup=build(L,{...E,add:[...E.add,tx]},req(tx));eq(dup,{status:'ambiguous_case'});
 const injected=JSON.parse(JSON.stringify(L));injected.cases[0].events[0][3]='  =1, "x"\nexample';
 eq(decode(build(injected,E,req(tx,'inspect')).csv)[1][5],"'  =1, \"x\"\nexample");
 console.log(`${checks} exact CSV assertions passed`);
}
