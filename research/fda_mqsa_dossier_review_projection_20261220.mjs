// Held, evidence-only FS-011 renderer input. This is not production admission.
const program = 'fda-mqsa';
const candidate = 'literal_dba_location_candidate_not_verified_same_facility';
const base = 'https://www.fda.gov/radiation-emitting-products/mqsa-reports-and-safety-notifications/';
const plain = /^[a-z][a-z_]*$/;
function day(s){
 if(typeof s!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(s))return false;
 const x=Date.parse(s+'T00:00:00Z');return Number.isFinite(x)&&new Date(x).toISOString().slice(0,10)===s;
}
function mqsa(s){return typeof s==='string'&&/^\d{6}$/.test(s)}
function validCase(c){
 if(!c||!mqsa(c.subject_mqsa_id)||!day(c.published)||c.id!==[program,c.subject_mqsa_id,c.published].join(':'))return false;
 if(typeof c.source!=='string'||!c.source.startsWith(base)||!/^mammography-facility-adverse-event-and-action-report-[a-z0-9-]+$/.test(c.source.slice(base.length)))return false;
 const isCandidate=c.association===candidate&&typeof c.candidate_cms_key==='string'&&/^[A-Z]{2}:\d{6}$/.test(c.candidate_cms_key);
 const isStandalone=c.association==='no_cms_association_asserted'&&c.candidate_cms_key===null;
 if(!isCandidate&&!isStandalone)return false;
 if(!Array.isArray(c.events)||!c.events.length)return false;
 const keys=new Set();
 for(const e of c.events){
   if(!Array.isArray(e)||e.length!==4||typeof e[0]!=='string'||!plain.test(e[0])||keys.has(e[0])||!day(e[1])||e[1]>c.published||typeof e[2]!=='string'||!plain.test(e[2])||typeof e[3]!=='string'||!e[3].trim())return false;
   keys.add(e[0]);
 }
 if(c.investigation_subjects!==undefined){
   if(!isStandalone||!Array.isArray(c.investigation_subjects)||!c.investigation_subjects.length)return false;
   const known=new Set();
   for(const s of c.investigation_subjects){
     if(!s||typeof s.publisher_label!=='string'||!s.publisher_label.trim()||!day(s.first)||!day(s.last)||s.first>s.last||s.last>c.published||(s.mqsa_id!==null&&(!mqsa(s.mqsa_id)||known.has(s.mqsa_id))))return false;
     if(s.mqsa_id!==null)known.add(s.mqsa_id);
   }
   if(!known.has(c.subject_mqsa_id))return false;
 }
 return true;
}
export function makeMqsaReview(ledger, {surface, reviewKey, caseId, eventId}={}){
 // The evidence module has no public serving path, even if input flags are edited.
 if(surface!=='private_review')return {status:'not_admitted'};
 if(ledger?.schema!==1||ledger.source_register_id!=='FS-011'||ledger.public_admission!==false||ledger.verified_current_certification!==false||ledger.status_as_of_today!=='not_evaluated'||!Array.isArray(ledger.cases)||!ledger.cases.every(validCase)||new Set(ledger.cases.map(c=>c.id)).size!==ledger.cases.length)return {status:'invalid_ledger'};
 if(typeof caseId!=='string'||typeof eventId!=='string')return {status:'exact_selection_required'};
 const c=ledger.cases.find(x=>x.id===caseId);
 if(!c)return {status:'case_not_found'};
 const dossier=reviewKey!==undefined;
 if(dossier&&(typeof reviewKey!=='string'||c.association!==candidate||reviewKey!==c.candidate_cms_key))return {status:'no_dossier_association'};
 const sourceEvent=c.events.find(e=>e[0]===eventId);
 if(!sourceEvent)return {status:'event_not_found'};
 const many=Array.isArray(c.investigation_subjects);
 const [id,date,type,actor]=sourceEvent;
 return {status:'historical_notice_review',issuer:'FDA',sourceUrl:c.source,caseId:c.id,published:c.published,
 association:dossier?'Unverified name and address match to the CMS directory':'No CMS identity asserted in this view',
 cmsReviewKey:dossier?c.candidate_cms_key:null,currentCertification:'Not evaluated', currentCompliance:'Not evaluated',
 event:{id,date,type,actor,scope:many?'notice':'single_reported_mqsa_subject',mqsaId:many?null:c.subject_mqsa_id},
 subjects:many?c.investigation_subjects.map(x=>({label:x.publisher_label, reportedMqsaId:x.mqsa_id,first:x.first,last:x.last})):[]};
}
