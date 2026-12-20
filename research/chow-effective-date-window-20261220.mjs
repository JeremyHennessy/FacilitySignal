// Offline only. The caller must separately verify source bytes and access.
const editions = new Map(Object.entries({"hospital-chow":"a8cb5111dee64780f2c5bd9b10fdd304140848eeeee2e4b2c5012c7421533648","snf-chow":"8214fe65ec7c9b291bf579bd9fcdd281fbf9bd8a593613e9db93b6f0d8bdbcb5"}));
const cutoff='2026-11-26', floor='2016-01-01';
function day(y,m,d){
 if(![y,m,d].every(Number.isInteger)||y<1000||y>9999||m<1||m>12||d<1)return null;
 const days=[31,y%4===0&&(y%100!==0||y%400===0)?29:28,31,30,31,30,31,31,30,31,30,31];
 return d>days[m-1]?null:[String(y),String(m).padStart(2,'0'),String(d).padStart(2,'0')].join('-');
}
function iso(x){const m=typeof x==='string'&&x.match(/^(\d{4})-(\d\d)-(\d\d)$/);
return m && m[0]===x && day(...m.slice(1).map(Number));}
export function classifyChowWindow(source,digest,literal,start,end){
 if(!editions.has(source)||editions.get(source)!==digest||!iso(start)||!iso(end)||start>end)return null;
 const out=(status,format)=>({status,format,confirmedDateConvention:false,
   confirmedFacility:null,currentOwnership:null,publicPromotion:false});
 if(typeof literal!=='string'||literal.length>16)return out('unknown','invalid_literal');
 const t=literal.trim(), fixed=iso(t), slash=t.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/);
 let candidates=fixed?[fixed]:[];
 if(!fixed&&slash){const [a,b,y]=slash.slice(1).map(Number);candidates=[...new Set([day(y,a,b),day(y,b,a)].filter(Boolean))];}
 if(!candidates.length)return out('unknown',t?'invalid_literal':'blank');
 if(candidates.some(d=>d<floor||d>cutoff))return out('unknown','candidate_outside_audit_bounds');
 const n=candidates.filter(d=>start<=d&&d<=end).length;
 return out(n===candidates.length?'definitely_inside':n===0?'definitely_outside':'interpretation_changes_membership',
   candidates.length===1?'unique_calendar_day':'multiple_calendar_days');
}
export function coverageFromAudit(audit){
 if(audit?.as_of!==cutoff||audit.qualification_run!==45838449075)return null;
 const out={};
 for(const [source,digest] of editions){
  const p=audit.sources?.[source], v=p?.date_format_states?.['EFFECTIVE DATE'];
  if(!v||p.sha256!==digest||p.release!=='2026-07-01/2026-09-30'||
     Object.keys(v).sort().join('|')!=='ambiguous_slash|mdy_only|same_date_multiple_formats'||
     !Object.values(v).every(n=>Number.isSafeInteger(n)&&n>=0)||
     Object.values(v).reduce((a,b)=>a+b,0)!==p.retained||
     p.candidate_date_bounds?.['EFFECTIVE DATE']?.['mdy|2016_through_asof']!==p.retained)return null;
  out[source]={retained:p.retained,ambiguous:v.ambiguous_slash,singleDay:v.mdy_only+v.same_date_multiple_formats};
 }
 return out;
}
