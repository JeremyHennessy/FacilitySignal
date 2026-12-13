// Isolated review module. This is program-level context, never a provider finding.
const DAY=/^\d{4}-\d{2}-\d{2}$/;
const properDay=x=>typeof x==='string'&&DAY.test(x)&&Number.isFinite(Date.parse(x))&&new Date(x).toISOString().slice(0,10)===x;
const seal='cms-medicare-hha-hospice-moratoria-2026-11';
const types=['home-health','hospice'];
const state=/^[A-Z]{2}$/;
const ccn=/^[A-Z0-9]{6}$/;
const safeRef=r=>{
  if (!r || typeof r.title!=='string' || !r.title || typeof r.url!=='string') return false;
  return /^https:\/\/(?:www\.govinfo\.gov|www\.cms\.gov)\/[A-Za-z0-9_.\/-]+$/.test(r.url);
};
export function enrollmentContext({providers, policy, asOf}) {
  if (!Array.isArray(providers)) return null;
  const matches=new Set(),programs=new Set();
  for (const r of providers) {
    if (!r || !types.includes(r.source) || typeof r.state!=='string' || !state.test(r.state)
        || typeof r.ccn!=='string' || !ccn.test(r.ccn)) continue;
    matches.add([r.source,r.state,r.ccn].join(':'));programs.add(r.source);
  }
  if (!matches.size) return null;
  const program=[...programs].sort();
  const base={program,scope:'Program-level Medicare context, not a finding about this provider.'};
  if (!properDay(asOf)||policy?.schema_version!==1||policy.policy_id!==seal||!properDay(policy.verified_as_of)
      || !properDay(policy.clocks?.formal_effective)||!properDay(policy.clocks.cms_operating_page)
      || !properDay(policy.clocks.federal_published)
      || policy.clocks.formal_effective>policy.clocks.cms_operating_page
      || policy.clocks.cms_operating_page>policy.clocks.federal_published
      || policy.clocks.federal_published>policy.verified_as_of
      || policy.clocks.duration_months!==6||policy.clocks.automatically_reopens!==false
      || policy.clocks.source_conflict_status!=='do_not_infer_filing_boundary') return {...base,status:'unavailable'};
  const facts=policy.applicability;
  if (!facts||!Array.isArray(facts.provider_types)||facts.provider_types.join('|')!==types.join('|')
      || !properDay(facts.initial_effective)||facts.initial_effective>=policy.clocks.formal_effective
      || ['initial_application_scope','existing_location_scope','existing_enrollment_scope','medicaid_chip_scope']
        .some(k=>typeof facts[k]!=='string'||!facts[k].trim())) return {...base,status:'unavailable'};
  const docRefs=program.map(x=>x==='hospice'?policy.references?.hospice:policy.references?.hha);
  docRefs.push(policy.references?.cms);
  if (!docRefs.every(safeRef)) return {...base,status:'unavailable'};
  const {formal_effective, cms_operating_page, federal_published}=policy.clocks;
  const summary={...base,checked:policy.verified_as_of,
    timeline:{initial:facts.initial_effective,federalEffective:formal_effective,cmsOperating:cms_operating_page,published:federal_published},
    sourceDisagreement:formal_effective!==cms_operating_page,months:policy.clocks.duration_months,refs:docRefs};
  if (asOf>policy.verified_as_of) return {...summary,status:'recheck'};
  if (formal_effective!==cms_operating_page&&asOf>=formal_effective&&asOf<=cms_operating_page)
    return {...summary,status:'boundary_unresolved'};
  if (asOf<federal_published) return {...summary,status:'historical_not_evaluated'};
  return {...summary,status:'documented',
    rows:[['Initial Medicare enrollment',facts.initial_application_scope],
          ['Same-state additions to an existing enrollment',facts.existing_location_scope],
          ['Existing participation',facts.existing_enrollment_scope],
          ['Medicaid and CHIP',facts.medicaid_chip_scope]]};
}

export function renderEnrollmentContext(document, model) {
  if (!model) return null;
  const make=(tag,value)=>{const e=document.createElement(tag);if(value!==undefined)e.textContent=value;return e;};
  const card=make('section');card.className='panel';card.setAttribute('aria-label','Medicare enrollment policy');
  card.append(make('h2','Medicare enrollment policy'),make('p',model.scope));
  const labels={'home-health':'Home health',hospice:'Hospice'};
  card.append(make('p',model.program.map(x=>labels[x]).join(' · ')+' | National'));
  if (model.status==='unavailable') {
    card.append(make('p','A verified policy record is unavailable. No current status is inferred.'));
    return card;
  }
  if (model.status==='recheck') card.append(make('p','Source last checked '+model.checked+'. Recheck current notices before treating this snapshot as current. No reopening date is inferred.'));
  else if (model.status==='boundary_unresolved') card.append(make('p','The official sources disagree on the effective day. No filing determination is made for this date.'));
  else if (model.status==='historical_not_evaluated') card.append(make('p','This edition does not classify the earlier filing period.'));
  else {
    card.append(make('p','CMS published a six-month extension. Its status was checked '+model.checked+'. The record does not establish an automatic reopening date.'));
    const list=make('dl');
    for (const [label,value] of model.rows) list.append(make('dt',label),make('dd',value));
    card.append(list);
  }
  const dates=make('dl');
  for(const [name,text] of [['Initial effective date',model.timeline.initial],
    ['Federal Register DATES field',model.timeline.federalEffective],['CMS enrollment page effective date',model.timeline.cmsOperating],
    ['Federal Register publication',model.timeline.published]]) dates.append(make('dt',name),make('dd',text));
  card.append(dates);
  if(model.sourceDisagreement)card.append(make('p','The two extension dates are retained separately; verify time-sensitive filings with the applicable Medicare contractor.'));
  const refs=make('ul');
  for(const src of model.refs)if(safeRef(src)){
    const item=make('li'),a=make('a',src.title);a.setAttribute('href',src.url);item.append(a);refs.append(item);
  }
  card.append(refs);
  return card;
}
