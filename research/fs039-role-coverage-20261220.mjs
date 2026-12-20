// Aggregate-only draft. This does not accept owner names, facility rows, or literals.
const roles = new Map([
  [
    "5% or greater direct ownership interest",
    [
      "direct_interest",
      true
    ]
  ],
  [
    "direct ownership interest",
    [
      "direct_interest",
      false
    ]
  ],
  [
    "5% or greater indirect ownership interest",
    [
      "indirect_interest",
      true
    ]
  ],
  [
    "indirect ownership interest",
    [
      "indirect_interest",
      false
    ]
  ],
  [
    "5% or greater mortgage interest",
    [
      "mortgage_or_security",
      false
    ]
  ],
  [
    "5% or greater security interest",
    [
      "mortgage_or_security",
      false
    ]
  ],
  [
    "managing control - governing body",
    [
      "management_or_officer",
      false
    ]
  ],
  [
    "contracted managing employee",
    [
      "management_or_officer",
      false
    ]
  ],
  [
    "w-2 managing employee",
    [
      "management_or_officer",
      false
    ]
  ],
  [
    "corporate director",
    [
      "management_or_officer",
      false
    ]
  ],
  [
    "corporate officer",
    [
      "management_or_officer",
      false
    ]
  ],
  [
    "operational/managerial control",
    [
      "management_or_officer",
      false
    ]
  ],
  [
    "general partnership interest",
    [
      "partnership_interest",
      false
    ]
  ],
  [
    "limited partnership interest",
    [
      "partnership_interest",
      false
    ]
  ],
  [
    "individual is an owner, partner or trustee of any adp of the snf",
    [
      "adp_related_role",
      false
    ]
  ],
  [
    "trustee of the snf",
    [
      "trustee",
      false
    ]
  ],
  [
    "adp of the snf",
    [
      "additional_disclosable_party",
      false
    ]
  ]
]);
const sourceSha = '7a103a44530a2cc8756d9a9d3cfa01819ad74ef67f59d7eefa798d5573518045';
export function roleContext(role) {
  const facts=roles.get(role);
  return facts ? {roleGroup:facts[0],percentageInDictionaryScope:facts[1]} : null;
}
export function summarizeReceipt(receipt) {
  if(receipt?.source_sha256!==sourceSha || receipt.publisher?.sha256!==sourceSha ||
     receipt.key!=='cms-nursing-ownership-organizations' || receipt.public_promotion!==false ||
     receipt.reuse_review!=='pending' || receipt.sha256_readback!==true || receipt.status!=='COMPLETE')return null;
  const p=receipt.summary;
  if(!p || p.source_id!=='FS-039' || p.dataset_id!=='y2hd-n93e' || p.individual_rows_retained!==0 ||
     p.public_rows_retained!==0 || p.reuse_review!=='pending')return null;
  const groups={};let total=0, eligible=0;
  const n=x=>Number.isSafeInteger(x)&&x>=0;
  if(!p.source_reported_roles||typeof p.source_reported_roles!=='object'||Array.isArray(p.source_reported_roles))return null;
  for(const [label,count] of Object.entries(p.source_reported_roles)){
    const role=roleContext(label);
    if(!role||!n(count))return null;
    total+=count;groups[role.roleGroup]=(groups[role.roleGroup]??0)+count;
    if(role.percentageInDictionaryScope)eligible+=count;
  }
  const literal=p.literal_evidence, shapes=literal?.percentage_format_counts, organization=p.dispositions?.stored_organization;
  if(!shapes || !Object.values(shapes).every(n) ||
     Object.keys(shapes).sort().join('|')!=='other_text_review|outside_dictionary_role_missing|percent_marked_shape' ||
     !n(total) || !n(eligible) || total===0 || total!==p.organization_role_rows ||
     total!==p.stored_organization_rows || total!==organization || total!==literal.retained_literal_rows ||
     eligible!==shapes.percent_marked_shape+shapes.other_text_review ||
     total-eligible!==shapes.outside_dictionary_role_missing ||
     literal.date_or_percentage_interpretation!=='not_qualified' ||
     p.association_date_states?.date_review!==total || Object.keys(p.association_date_states).length!==1 ||
     p.ownership_value_states?.value_review!==total || Object.keys(p.ownership_value_states).length!==1 ||
     !n(p.dispositions.excluded_individual)||!n(p.dispositions.excluded_unknown_owner_type)||
     p.input_rows!==total+p.dispositions.excluded_individual+p.dispositions.excluded_unknown_owner_type)return null;
  return {source:'FS-039',sourceEdition:'2026-10-28',grain:'reported organization-role observations',
    roleObservations:total,roleGroups:groups,
    percentageScope:{inDictionaryScope:eligible,outsideDictionaryScope:total-eligible,
      percentMarkedShape:shapes.percent_marked_shape,otherTextReview:shapes.other_text_review,
      normalizedValues:0},
    associationDates:{reviewNeeded:total,normalizedValues:0},
    entityOwnershipStatus:null,currentRelationshipStatus:null,publicPromotion:false};
}
