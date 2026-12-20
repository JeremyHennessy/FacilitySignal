import {readMqsaHistoricalEvent} from './fda_mqsa_explicit_event_identity_20261220.mjs';
const headers=['case_id','event_id','fda_notice_date','event_date','event_type','reported_actor','event_subject_scope','reported_event_mqsa_id','subject_attribution','cms_review_candidate_key','association_limit','current_certification','current_compliance','fda_notice_url'];
const cell=value=>{
 let s=value==null?'':String(value);
 if(/^[\s\u0000-\u001f]*[=+\-@]/.test(s)||/^[\t\r\n]/.test(s))s="'"+s;
 return '"'+s.replaceAll('"','""')+'"';
};
// Not a public export surface, a download handler, or an authentication boundary.
export function buildMqsaCaseReviewCsv(ledger,extension,q={}){
 if(q.surface!=='private_review')return {status:'not_admitted'};
 if(typeof q.caseId!=='string'||!q.caseId||('eventId' in q&&typeof q.eventId!=='string'))return {status:'exact_selection_required'};
 if(!Array.isArray(ledger?.cases)||!Array.isArray(extension?.add))return {status:'invalid_extension'};
 const choices=[...ledger.cases,...extension.add].filter(c=>c?.id===q.caseId);
 if(choices.length!==1)return {status:choices.length?'ambiguous_case':'case_not_found'};
 const events=choices[0].events;
 if(!Array.isArray(events)||!events.length)return {status:'invalid_ledger'};
 const ids='eventId' in q?[q.eventId]:events.map(e=>Array.isArray(e)?e[0]:null);
 const csv=[headers];
 for(const eventId of ids){
  const v=readMqsaHistoricalEvent(ledger,extension,{...q,eventId});
  if(v.status!=='historical_notice_review')return {status:v.status};
  const e=v.event;
  csv.push([v.caseId,e.id,v.published,e.date,e.type,e.actor,e.scope,e.mqsaId,e.attribution,v.cmsReviewKey,v.association,v.currentCertification,v.currentCompliance,v.sourceUrl]);
 }
 return {status:'historical_review_csv',rowCount:ids.length,type:'text/csv; charset=utf-8',csv:csv.map(r=>r.map(cell).join(',')).join('\r\n')+'\r\n'};
}
