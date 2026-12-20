import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { classifyChowWindow, coverageFromAudit } from './chow-effective-date-window-20261220.mjs';
const fixture=JSON.parse(readFileSync(new URL('./pecos_date_classification_qualification_20261126.json',import.meta.url),'utf8'));
let n=0;function eq(a,b){assert.equal(a,b);n++;}
const c=coverageFromAudit(fixture);
for(const [s,a,b,d] of [['hospital-chow',779,544,235],['snf-chow',5340,3832,1508]]){
 eq(c[s].retained,a);eq(c[s].ambiguous,b);eq(c[s].singleDay,d);
}
const s='snf-chow',h=fixture.sources[s].sha256;
for(const [t,a,b,status,f] of [
 ['01/02/2024','2024-01-01','2024-02-29','definitely_inside','multiple_calendar_days'],
 ['01/02/2024','2024-01-01','2024-01-31','interpretation_changes_membership','multiple_calendar_days'],
 ['01/02/2024','2024-01-10','2024-01-20','definitely_outside','multiple_calendar_days'],
 ['01/01/2024','2024-01-01','2024-01-01','definitely_inside','unique_calendar_day'],
 ['2/29/2024','2024-02-29','2024-02-29','definitely_inside','unique_calendar_day'],
 ['2/29/2025','2024-01-01','2026-01-01','unknown','invalid_literal'],
 ['2024-02-29','2024-02-29','2024-02-29','definitely_inside','unique_calendar_day'],
 ['01/12/2026','2026-01-01','2026-11-26','unknown','candidate_outside_audit_bounds'],
 ['12/31/2015','2025-01-01','2026-11-26','unknown','candidate_outside_audit_bounds'],
 ['','2024-01-01','2024-01-02','unknown','blank']
]){
 const o=classifyChowWindow(s,h,t,a,b);
 eq(o.status,status);eq(o.format,f);eq(o.confirmedDateConvention,false);
 eq(o.confirmedFacility,null);eq(o.currentOwnership,null);eq(o.publicPromotion,false);
}
eq(classifyChowWindow(s,h,'01/01/2024','2024-01-02','2024-01-01'),null);
eq(classifyChowWindow(s,h,'01/01/2024','2024-02-30','2024-06-01'),null);
eq(classifyChowWindow(s,'another edition','01/01/2024','2024-01-01','2024-01-01'),null);
eq(classifyChowWindow('hospital-chow',h,'01/01/2024','2024-01-01','2024-01-01'),null);
const bad=JSON.parse(JSON.stringify(fixture));bad.sources[s].date_format_states['EFFECTIVE DATE'].ambiguous_slash++;
eq(coverageFromAudit(bad),null);console.log(n+' assertions passed');
