// Offline-only presenter for a source shard already byte-verified by its caller.
const links = {
  cms: 'https://www.cms.gov/medicare/health-safety-standards/certification-compliance/public-notices',
  medicare: 'https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-G/part-489/subpart-E/section-489.53#p-489.53(d)(4)',
  clia: 'https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-G/part-493/subpart-R/section-493.1840'
};
export const expectedNoticeShardDigest = '7e380451a8ae0c2c4927656ba9aa95ea8e967b4c13ed85fe9c12b5f559a5cfbc';
const categories = new Set(["Ambulatory Surgical Center (ASC)","Clinical Lab","Critical Access Hospital (CAH)","End Stage Renal Disease Facility (ESRDs)","Home Health Agency (HHA)","Hospice","Hospital","Intermediate Care Facility for Individuals with Intellectual Disabilities (ICF/IID)","Nursing Facility (NF)","Organ Procurement Organization (OPO)","Outpatient Physical Therapy (OPT)","Psychiatric Residential Treatment Facility (PRTF)","Rural Health Clinic (RHC)","Skilled Nursing Facility (SNF)"]);
const actions = new Map([
  [
    "Termination Notice",
    [
      "medicare-notice",
      "The reported notice date is not the effective termination date. Check the original notice and any later agency action.",
      "medicare"
    ]
  ],
  [
    "Rescission of Termination Notice",
    [
      "medicare-rescission",
      "This is a reported withdrawal notice. The row does not identify which notice was withdrawn or establish present participation.",
      "cms"
    ]
  ],
  [
    "Cancellation of Approval to receive Medicare",
    [
      "medicare-cancellation",
      "The retained label does not establish the effective date, reason, or current participation.",
      "cms"
    ]
  ],
  [
    "Limitation of CLIA cert",
    [
      "clia-limitation",
      "The row reports a limitation, not necessarily a stop on all testing. It does not specify the affected tests or current certificate standing.",
      "clia"
    ]
  ],
  [
    "Limitation of CLIA cert Lifted",
    [
      "clia-limitation-lifted",
      "The row reports the lifting of a limitation. It does not identify the prior action or establish that other restrictions ended.",
      "cms"
    ]
  ],
  [
    "Revocation of CLIA cert",
    [
      "clia-revocation",
      "The row reports a revocation notice. It does not establish the effective date or current certificate standing.",
      "clia"
    ]
  ],
  [
    "Suspension of CLIA cert",
    [
      "clia-suspension",
      "The row reports a suspension notice. It does not establish scope, effective date, or current certificate standing.",
      "clia"
    ]
  ]
]);
export function noticeContext(verifiedShardDigest, providerType, action) {
  if (verifiedShardDigest !== expectedNoticeShardDigest) return null;
  const entry = actions.get(action);
  const applicable = categories.has(providerType) && entry &&
    entry[0].startsWith('clia-') === (providerType === 'Clinical Lab');
  const [kind,text,key] = applicable ? entry : ['unresolved','No action interpretation is supported for this label and provider category.','cms'];
  return {kind,text,contextUrl:links[key],contextOnly:true,dateLabel:'Reported notice date',
    effectiveDate:null,currentStanding:null,pairedAction:null};
}
