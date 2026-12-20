import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {roleContext,summarizeReceipt} from './fs039-role-coverage-20261220.mjs';
const fixture=JSON.parse(readFileSync(new URL('./fs039_nursing_ownership_archive_receipt_20261126.json',import.meta.url),'utf8')).receipt;
const t=summarizeReceipt(fixture);let checks=0;
function eq(a,b){assert.equal(a,b);checks++;}
eq(t.roleObservations,71270);eq(t.roleGroups.additional_disclosable_party,30239);
eq(t.roleGroups.direct_interest,10196);eq(t.roleGroups.indirect_interest,14146);
eq(t.roleGroups.mortgage_or_security,3177);eq(t.roleGroups.management_or_officer,12442);
eq(t.roleGroups.partnership_interest,685);eq(t.roleGroups.trustee,385);
eq(t.percentageScope.inDictionaryScope,17310);eq(t.percentageScope.outsideDictionaryScope,53960);
eq(t.percentageScope.percentMarkedShape,9813);eq(t.percentageScope.otherTextReview,7497);
eq(t.percentageScope.normalizedValues,0);eq(t.associationDates.reviewNeeded,71270);
eq(t.associationDates.normalizedValues,0);eq(t.entityOwnershipStatus,null);eq(t.currentRelationshipStatus,null);
eq(Object.values(t.roleGroups).reduce((a,b)=>a+b,0),71270);
eq(roleContext('direct ownership interest').percentageInDictionaryScope,false);
eq(roleContext('5% or greater direct ownership interest').percentageInDictionaryScope,true);
eq(roleContext('__proto__'),null);
const negatives=[
 r=>r.public_promotion=true, r=>r.sha256_readback=false,
 r=>r.publisher.sha256='new', r=>r.source_sha256='new',
 r=>r.summary.public_rows_retained=1, r=>r.summary.individual_rows_retained=1,
 r=>r.summary.source_reported_roles['unknown label']=1,
 r=>r.summary.literal_evidence.percentage_format_counts.other_text_review++,
 r=>r.summary.literal_evidence.percentage_format_counts.invented=0,
 r=>r.summary.association_date_states['iso_date']=1,
 r=>r.summary.ownership_value_states['numeric_literal']=1,
 r=>r.summary.reuse_review='approved',
 r=>r.summary.organization_role_rows='71270',
 r=>r.summary.dispositions.excluded_individual++
];
for(const x of negatives){const r=JSON.parse(JSON.stringify(fixture));x(r);eq(summarizeReceipt(r),null);}
console.log(checks+' assertions passed');
