import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';

const receipt = JSON.parse(readFileSync(new URL('../research/qcor_ao_disclosure_clock_20261211.json', import.meta.url), 'utf8'));
const prior = JSON.parse(readFileSync(new URL('../'+receipt.prior_evidence_path, import.meta.url), 'utf8'));

// Evidence-review fixture only. This is not a publication or permission function.
function classify(x, effective) {
  if (x.kind === 'ao_plan') {
    if (x.date < effective) return 'NOT_YET_EFFECTIVE_SPECIFIC_RULE';
    if (!x.published || !x.approved || x.authority !== 'cms') return 'WAIT_FOR_EXACT_APPROVED_PUBLIC_AO_DOCUMENT';
    return 'REVIEW_AO_LEVEL_EVIDENCE_ONLY';
  }
  if (x.kind === 'transplant_rule') return 'HOLD_NO_ACTUAL_PROGRAM_OR_HOST_EVIDENCE';
  if (x.kind === 'historic_prtf_listing') return 'METADATA_ONLY_NARRATIVE_AND_AUTHORITY_HOLD';
  if (!x.authority || x.authority === 'unknown') return 'HOLD_EXACT_SOURCE_AUTHORITY';
  if (x.authority === 'ao') {
    if (x.published && (['hha','hospice'].includes(x.family) || (x.enforcementCase && x.exactCaseLink))) return 'REVIEW_EXACT_EXCEPTION_AND_FIELD_SCOPE';
    return 'HOLD_AO_FACILITY_DISCLOSURE';
  }
  if (x.authority === 'state' && x.published) return 'REVIEW_EXACT_STATE_SOURCE_AND_FIELD_SCOPE';
  return 'HOLD_EXACT_SOURCE_AUTHORITY';
}
assert.equal(receipt.effective_on, '2027-06-16');
assert.equal(receipt.published_on, '2026-06-16');
assert.equal(receipt.affected_pinned_counts.asc + receipt.affected_pinned_counts.rhc, 78005);
for (const [key,value] of Object.entries(receipt.affected_pinned_counts)) assert.equal(value, prior.families[key].source_observations);
assert.equal(Object.values(prior.families).reduce((n,x)=>n+x.source_observations,0), receipt.all_eight_overlap_count);
assert.equal(receipt.new_public_observations + receipt.private_rows_read + receipt.workbook_downloads,0);
assert.equal(new Set(receipt.fixtures.map(x=>x.case_label)).size, receipt.fixtures.length);
for (const {case_label,input,expected} of receipt.fixtures) assert.equal(classify(input,receipt.effective_on),expected,case_label);
console.log(JSON.stringify({status:'PASS_METADATA_ONLY',cases:receipt.fixtures.length,affectedFamilies:Object.keys(receipt.affected_pinned_counts).length,newPublicObservations:0}));
