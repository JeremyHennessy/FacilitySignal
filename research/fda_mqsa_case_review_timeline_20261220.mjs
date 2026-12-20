import {readMqsaHistoricalEvent} from './fda_mqsa_explicit_event_identity_20261220.mjs';

// Review only: no authenticated/public route, state machine, or certification decision.
export function buildMqsaReviewPeriods(ledger,extension,q={}){
 if(q.surface!=='private_review')return {status:'not_admitted'};
 if(typeof q.caseId!=='string'||!q.caseId||'eventId' in q)return {status:'exact_case_required'};
 if(!Array.isArray(ledger?.cases)||!Array.isArray(extension?.add))return {status:'invalid_extension'};
 const selection=[...ledger.cases,...extension.add].filter(x=>x?.id===q.caseId);
 if(selection.length!==1)return {status:selection.length?'ambiguous_case':'case_not_found'};
 if(!Array.isArray(selection[0].events)||!selection[0].events.length)return {status:'invalid_ledger'};
 const days=new Map();
 let source;
 for(const raw of selection[0].events){
  const row=readMqsaHistoricalEvent(ledger,extension,{...q,eventId:raw?.[0]});
  if(row.status!=='historical_notice_review')return {status:row.status};
  source=row;
  const {date,id,type,actor,scope,mqsaId,attribution}=row.event;
  if(!days.has(date))days.set(date,[]);
  days.get(date).push({id,type,actor,scope,mqsaId,attribution:attribution??null});
 }
 return {status:'historical_notice_timeline_review',caseId:source.caseId,
   source:{issuer:source.issuer,url:source.sourceUrl,published:source.published},
   association:source.association,cmsReviewKey:source.cmsReviewKey,
   currentCertification:source.currentCertification,currentCompliance:source.currentCompliance,
   days:[...days].sort(([a],[b])=>a<b?-1:a>b?1:0).map(([date,events])=>({date,events,sameDayOrder:'not_established'}))};
}
