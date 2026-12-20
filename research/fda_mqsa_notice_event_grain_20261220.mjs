import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
const ledger={"schema":1,"source_register_id":"FS-011","public_admission":false,"verified_current_certification":false,"main":"eeffe3b846d93abdf499d26bb8611025989f4524","cms_directory":{"git_blob":"b0f0c73946064b5cb754912f685d2fcf975fb02b","edition":"2026-11-12","records":5435},"cases":[{"id":"fda-mqsa:194290:2021-01-21","published":"2021-01-21","source":"https://www.fda.gov/radiation-emitting-products/mqsa-reports-and-safety-notifications/mammography-facility-adverse-event-and-action-report-january-21-2021-ochiltree-county-hospital","subject_mqsa_id":"194290","candidate_cms_key":"TX:451359","association":"literal_dba_location_candidate_not_verified_same_facility","events":[["inspect","2020-06-10","annual_mqsa_inspection","TX certifier"],["review_start","2020-08-26","additional_review_initiated","TX certifier"],["review_result","2020-09-29","adverse_review_result_notice","TX accreditor"],["violation","2020-09-29","notice_of_violation","TX certifier"],["system_failure","2020-09-29","notice_of_mammography_system_failure","TX certifier"],["notification_done","2020-12-10","patient_provider_notification_complete","TX certifier"],["suspension_rescinded","2020-12-10","certificate_suspension_rescinded","TX certifier"]]},{"id":"fda-mqsa:247764:2023-02-07","published":"2023-02-07","source":"https://www.fda.gov/radiation-emitting-products/mqsa-reports-and-safety-notifications/mammography-facility-adverse-event-and-action-report-february-7-2023-advanced-women-imaging","subject_mqsa_id":"247764","candidate_cms_key":null,"association":"no_cms_association_asserted","investigation_subjects":[{"publisher_label":"AWI-1","mqsa_id":"242249","first":"2015-03-10","last":"2020-03-10"},{"publisher_label":"AWI-2","mqsa_id":"245768","first":"2020-03-11","last":"2021-05-10"},{"publisher_label":"Bergenline","mqsa_id":"247764","first":"2021-12-21","last":"2022-07-28"},{"publisher_label":"Women’s Imaging Center","mqsa_id":null,"first":"2022-08-30","last":"2022-09-08"}],"events":[["investigate_location","2022-06-15","for_cause_inspection","FDA and NJ"],["accreditation_revoked","2022-06-29","provisional_accreditation_revoked","ACR"],["certificate_notice","2022-09-14","certificate_not_in_effect_notice","FDA"],["intent","2022-09-14","intent_to_revoke_notice","FDA"],["certificate_revoked","2023-01-04","certificate_revoked","FDA"]]}],"status_as_of_today":"not_evaluated","newsletter_write_or_outreach":false};
let checks=0;function eq(a,b){assert.deepEqual(a,b);checks++}
function compareDirectory(pack){
 if(pack.release!==ledger.cms_directory.edition||pack.records.length!==ledger.cms_directory.records)throw Error("Directory edition or scope");
 const norm=s=>String(s).trim().toUpperCase().replace(/[^A-Z0-9 ]/g,"").replace(/\s+/g," ");
 const at=pack.records.filter(r=>[r.name,r.address,r.city,r.state,r.zip].map(norm).join("|")==="OCHILTREE GENERAL HOSPITAL|3101 GARRETT DRIVE|PERRYTON|TX|79070");
 const key=at.length===1?"TX:"+at[0].ccn:null;
 if(key!==ledger.cases[0].candidate_cms_key||pack.records.filter(r=>r.state+":"+r.ccn===key).length!==1)return null;
 return key;
}
function replay(pack){
 eq(compareDirectory(pack),"TX:451359");
 const tx=ledger.cases[0],nj=ledger.cases[1];
 eq(tx.subject_mqsa_id,"194290");eq(tx.candidate_cms_key,"TX:451359");
 eq(tx.events.map(x=>x[1]).filter(x=>x==="2020-09-29").length,3);
 eq(tx.events.filter(x=>x[1]==="2020-12-10").length,2);
 eq(tx.events.at(-1)[2],"certificate_suspension_rescinded");
 eq(tx.events.some(x=>x[1]===tx.published),false);
 eq(nj.investigation_subjects.length,4);
 eq(new Set(nj.investigation_subjects.map(r=>r.mqsa_id).filter(Boolean)).size,3);
 eq(nj.investigation_subjects.filter(r=>r.mqsa_id===null).length,1);
 eq(nj.candidate_cms_key,null);
 eq(nj.events.filter(x=>x[1]==="2022-09-14").length,2);
 eq(nj.events.at(-1).slice(1),["2023-01-04","certificate_revoked","FDA"]);
 for(const c of ledger.cases){
  eq(new Set(c.events.map(x=>x[0])).size,c.events.length);
  eq(c.events.every(x=>x[1]<=c.published),true);
  eq(c.events.every(x=>x[1]!==c.published),true);
 }
 eq(ledger.verified_current_certification,false);eq(ledger.public_admission,false);
 const sample=pack.records.findIndex(r=>r.ccn==="451359"&&r.state==="TX");
 for(const update of [{ccn:"000000"},{state:"NM"},{city:"HOUSTON"},{name:"OTHER HOSPITAL"},{address:"3101 GARRETT DRIVE UNIT 2"}]){
  const rows=pack.records.slice(); rows[sample]={...rows[sample],...update};
  eq(compareDirectory({...pack,records:rows}),null);
 }
 const repeated=pack.records.slice();repeated[(sample+1)%repeated.length]={...repeated[sample]};
 eq(compareDirectory({...pack,records:repeated}),null);
 return checks;
}

const p=process.argv[2];
if(!p)throw Error("Supply exact public CMS hospital directory JSON from the pinned main");
const bytes=readFileSync(p);
const gitHash=createHash("sha1").update("blob "+bytes.length+"\0").update(bytes).digest("hex");
if(gitHash!==ledger.cms_directory.git_blob)throw Error("Wrong public CMS source blob");
console.log(replay(JSON.parse(bytes))+" MQSA source-grain checks passed");
