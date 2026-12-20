import {makeMqsaReview} from './fda_mqsa_dossier_review_projection_20261220.mjs';
// Explicit source attribution for review; this does not authenticate or publish anything.
export function readMqsaHistoricalEvent(ledger, extension, query={}){
 if(query.surface!=='private_review')return {status:'not_admitted'};
 if(extension?.schema!==1||extension.inputRegister!=='FS-011'||extension.public_admission!==false||extension.cms_blob!==ledger?.cms_directory?.git_blob||!Array.isArray(extension.add)||!Array.isArray(extension.explicit_subjects)||!Array.isArray(ledger?.cases))return {status:'invalid_extension'};
 const combined={...ledger,cases:[...ledger.cases,...extension.add]};
 const core=makeMqsaReview(combined,query);
 if(core.status==='invalid_ledger')return core;
 const unique=new Set();
 for(const a of extension.explicit_subjects){
   const row=combined.cases.find(c=>c.id===a?.caseId);
   const key=JSON.stringify([a?.caseId,a?.eventId]);
   if(!row||unique.has(key)||typeof a.eventId!=='string'||!row.events.some(e=>e[0]===a.eventId)||typeof a.mqsaId!=='string'||!Array.isArray(row.investigation_subjects)||!row.investigation_subjects.some(s=>s.mqsa_id===a.mqsaId)||typeof a.basis!=='string'||!a.basis.trim())return {status:'invalid_explicit_subject'};
   unique.add(key);
 }
 if(core.status!=='historical_notice_review')return core;
 const explicit=extension.explicit_subjects.find(a=>a.caseId===core.caseId&&a.eventId===core.event.id);
 if(!explicit)return core;
 return {...core,event:{...core.event,scope:'explicit_reported_mqsa_subject',mqsaId:explicit.mqsaId,attribution:explicit.basis}};
}
