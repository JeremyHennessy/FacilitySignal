/**
 * Review-only REH predecessor card. Not imported by product/product.js.
 * The caller must authenticate the admitted enrollment edition and use the existing
 * exact-state, byte/manifest-verified CAH loader. Never use URL flags as an admission.
 */
const STATE = /^[A-Z]{2}$/;
const SIX = /^[A-Z0-9]{6}$/;
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const SHA = /^[a-f0-9]{64}$/;
const isDate = value => typeof value === 'string' && DATE.test(value)
  && Number.isFinite(Date.parse(value))
  && new Date(value).toISOString().slice(0, 10) === value;
const six = value => typeof value === 'string' && SIX.test(value);
const stateCode = value => typeof value === 'string' && STATE.test(value);
const sha = value => typeof value === 'string' && SHA.test(value);

export function priorRehCahModel({facility, enrollment, enrollmentVersion, cahPack, cahSource, nativeSurveyRef}) {
  if (!facility || facility.source !== 'hospital' || !stateCode(facility.state) || !six(facility.ccn)
      || !enrollment || enrollment.state !== facility.state || enrollment.ccn !== facility.ccn
      || enrollment.type !== '00-24' || typeof enrollmentVersion !== 'string'
      || !enrollmentVersion || enrollment.version !== enrollmentVersion) return null;
  const cutoff = enrollment.earliestApproved;
  const ids = enrollment.previousCcns;
  if (cutoff === '' && Array.isArray(ids) && !ids.length) return Object.freeze({status:'publisher-unreported'});
  if (!isDate(cutoff) || !Array.isArray(ids) || !ids.length || ids.length > 20
      || !ids.every(six) || new Set(ids).size !== ids.length || ids.includes(facility.ccn)) return null;
  const base = {status:'verified', approvalDate:cutoff, state:facility.state, version:enrollmentVersion};
  // No broad fallback: a wrong source, missing state shard or parser remains unavailable.
  if (!sha(cahSource) || !cahPack || cahPack.state !== facility.state
      || cahPack.source_sha256 !== cahSource || !Array.isArray(cahPack.rows)
      || typeof nativeSurveyRef !== 'function') return {...base,status:'unavailable'};
  const buckets = new Map(ids.map(id => [id, {ccn:id,observations:0,memo:0,tag:0,events:new Map()}]));
  const ordinals = new Set();
  for (const row of cahPack.rows) {
    if (!Array.isArray(row) || !buckets.has(row[1])) continue;
    if (row[4] !== facility.state || row[5] !== 'qualified_postal_code') continue;
    if (!isDate(row[3])) return {...base,status:'unavailable'};
    if (row[3] >= cutoff) continue; // Strictly earlier, not same-day or later.
    const params = new URLSearchParams({state:facility.state,ccn:row[1],event:row[2],date:row[3],edition:cahSource});
    const ref = nativeSurveyRef(params);
    if (!ref || [...params].some(([k,v])=>ref[k]!==v) || !Number.isSafeInteger(row[0]) || row[0]<=0
        || ordinals.has(row[0]) || !['memo','nonmemo_tag'].includes(row[11]))
      return {...base,status:'unavailable'};
    ordinals.add(row[0]);
    const b = buckets.get(row[1]), key = row[3] + ':' + row[2];
    b.observations++;
    if (row[11]==='memo') b.memo++; else b.tag++;
    let group = b.events.get(key);
    if (!group) {
      group={date:row[3],event:row[2],memo:0,tag:0,href:'#cah-regulatory?'+params.toString()};
      b.events.set(key,group);
    }
    if (row[11]==='memo') group.memo++; else group.tag++;
  }
  return {...base, predecessors:[...buckets.values()].map(bucket => {
    const groups = [...bucket.events.values()].sort((a,b)=>b.date.localeCompare(a.date)||a.event.localeCompare(b.event));
    return {ccn:bucket.ccn,observations:bucket.observations,memo:bucket.memo,tag:bucket.tag,
      groupCount:groups.length, latest:groups.filter(g=>g.date===groups[0].date)};
  })};
}

/** Return an accessible native panel using only DOM text and exact internal hash links. */
export function renderPriorRehCah(document, model) {
  if (!model) return null;
  const make = (tag,text) => {
    const el=document.createElement(tag);
    if (text!==undefined) el.textContent=text;
    return el;
  };
  const section=make('section');
  section.className='panel';
  section.setAttribute('aria-label','Medicare enrollment history');
  section.append(make('h2','Medicare enrollment history'));
  if (model.status==='publisher-unreported') {
    section.append(make('p','CMS did not report a previous provider number or enrollment approval date in this edition.'));
    return section;
  }
  section.append(make('p','Earliest approved REH enrollment: ' + model.approvalDate + ' (CMS PECOS). This is not a certification effective date.'));
  section.append(make('small','Earlier Critical Access Hospital (CAH) surveys are listed under the CMS-reported previous provider number. They do not establish current compliance or property identity. Memo rows are not deficiency citations.'));
  if (model.status!=='verified') {
    section.append(make('p','Verified earlier CAH observations are unavailable. No compliance conclusion inferred.'));
    return section;
  }
  for (const prior of model.predecessors) {
    const article=make('article');
    article.append(make('h3','Previous provider number: '+prior.ccn));
    if (!prior.groupCount) {
      article.append(make('p','No matching earlier CAH survey in this retained edition. This does not mean there were no inspections.'));
    } else {
      article.append(make('p',prior.groupCount+' reported survey groups; '+prior.observations+' retained observations, including '+prior.memo+' memo rows.'));
      const list=make('ul');
      list.setAttribute('aria-label','Latest earlier reported survey groups');
      for (const group of prior.latest) {
        // In addition to model checks, renderer refuses any route outside native CAH exact details.
        const href = new URL(group.href,'https://review.invalid/');
        if (href.origin!=='https://review.invalid' || href.pathname!=='/' || !group.href.startsWith('#cah-regulatory?')) continue;
        const text=group.date+' · event '+group.event+(group.tag===0?' · memo only':'');
        const link=make('a',text);
        link.setAttribute('href',group.href);
        const item=make('li');
        item.append(link);
        list.append(item);
      }
      article.append(list);
    }
    section.append(article);
  }
  return section;
}

const HOSPITAL_QCOR_SOURCE = '0827c681005f3fe61b5e46f6448c3128456b5a7b25b0318738ab764d418c4eec';
const HOSPITAL_QCOR_CAPTURE = '2026-11-25T19:05:37.859410+00:00';
const SOURCE_REF_LIMIT = 7;
const safeOrdinal = value => Number.isSafeInteger(value) && value >= 1 && value < 100000000;

/**
 * Optional separately typed supplement to a verified REH CAH projection.
 * readHospitalQcor must wrap the existing canonical manifest/shard verifier and
 * bind its result to the originally requested old state/CCN, not to user input
 * or to any alternative source. This review module has no network client of its own.
 * Until the lineage fields are admitted, neither function is wired in product.
 */
export async function priorRehHospitalSupplement({priorModel, readHospitalQcor, signal}) {
  // The qualified cohort is CAH no-match only. Unavailable CAH is not no-match.
  if (signal?.aborted || priorModel?.status !== 'verified'
      || !stateCode(priorModel.state) || !isDate(priorModel.approvalDate)
      || !Array.isArray(priorModel.predecessors) || !priorModel.predecessors.length
      || priorModel.predecessors.length > SOURCE_REF_LIMIT
      || priorModel.predecessors.some(x => !x || !six(x.ccn) || x.groupCount !== 0)
      || new Set(priorModel.predecessors.map(x => x.ccn)).size !== priorModel.predecessors.length
      || typeof readHospitalQcor !== 'function') return null;
  const {state,approvalDate} = priorModel;
  const results = await Promise.all(priorModel.predecessors.map(async ({ccn}) => {
    const unavailable = {ccn, status: 'unavailable'};
    let got;
    try { got = await readHospitalQcor(ccn, state, signal); }
    catch { return unavailable; }
    if (!got || got.ccn !== ccn || got.state !== state
        || got.manifest?.source?.source_id !== 'FS-020'
        || got.manifest.source.source_sha256 !== HOSPITAL_QCOR_SOURCE
        || got.manifest.source.source_capture !== HOSPITAL_QCOR_CAPTURE) return unavailable;
    if (got.record !== null && !Array.isArray(got.record?.rows)) return unavailable;
    const events = new Map(), ordinals = new Set();
    let earlier=0, memo=0, tagged=0, undated=0, ungrouped=0, notEarlier=0;
    for (const row of got.record?.rows || []) {
      if (!Array.isArray(row) || row.length !== 10 || !safeOrdinal(row[0])
          || ordinals.has(row[0]) || !['memo','tag'].includes(row[7])) return unavailable;
      ordinals.add(row[0]);
      if (!isDate(row[2])) { undated++; continue; }
      if (row[2] >= approvalDate) { notEarlier++; continue; }
      earlier++;
      if (row[7] === 'memo') memo++; else tagged++;
      if (typeof row[1] !== 'string' || !row[1].length) { ungrouped++; continue; }
      const key=JSON.stringify([row[1],row[2]]);
      const g=events.get(key)||{event:row[1],date:row[2],ordinal:row[0],memo:0,tag:0};
      g.ordinal=Math.min(g.ordinal,row[0]);
      if (row[7] === 'memo') g.memo++; else g.tag++;
      events.set(key,g);
    }
    const groups=[...events.values()].sort((a,b)=>b.date.localeCompare(a.date)||a.event.localeCompare(b.event)||a.ordinal-b.ordinal);
    const latest=groups.filter(g=>g.date===groups[0].date).map(g=>({...g,
      href:'#hospital-finding?'+new URLSearchParams({ccn,state,ordinal:String(g.ordinal),qcor_view:'survey'}).toString()
    }));
    return {ccn,status:'verified',earlier,memo,tagged,undated,ungrouped,notEarlier,groupCount:groups.length,latest};
  }));
  if (signal?.aborted) return null;
  return {state,approvalDate,capture:HOSPITAL_QCOR_CAPTURE,results};
}

export function renderPriorRehHospitalQcor(document, supplement) {
  if (!supplement) return null;
  const make=(tag,text)=>{
    const el=document.createElement(tag);
    if (text!==undefined) el.textContent=text;
    return el;
  };
  const section=make('section');section.className='panel';
  section.setAttribute('aria-label','Earlier Hospital QCOR survey evidence');
  section.append(make('h2','Earlier Hospital QCOR survey evidence'));
  section.append(make('small','Separate historical hospital source, captured November 25, 2026. These records are shown under the previously reported provider number, not as current compliance or certification.'));
  for (const r of supplement.results) {
    const article=make('article');article.append(make('h3','Previous provider number: '+r.ccn));
    if (r.status!=='verified') article.append(make('p','Verified Hospital QCOR evidence is unavailable. No result was inferred from another source.'));
    else if (!r.earlier) article.append(make('p','No confirmed earlier records in this retained Hospital QCOR edition. This does not mean there were no inspections.'));
    else {
      article.append(make('p',r.groupCount+' reported survey groups from '+r.earlier+' dated earlier observations, including '+r.memo+' memo rows.'));
      if (r.ungrouped) article.append(make('p',r.ungrouped+' dated observations have no reported survey key.'));
      if (r.latest.length) {
        const ul=make('ul');ul.setAttribute('aria-label','Latest earlier reported Hospital QCOR survey groups');
        for (const g of r.latest) {
          // Rebuild, rather than accepting a URL from source or a mutable model.
          if (!stateCode(supplement.state)||!six(r.ccn)||!safeOrdinal(g.ordinal)||!isDate(g.date)) continue;
          const target='#hospital-finding?'+new URLSearchParams({ccn:r.ccn,state:supplement.state,ordinal:String(g.ordinal),qcor_view:'survey'}).toString();
          const li=make('li'),a=make('a',g.date+' · event '+g.event+(g.tag===0?' · memo only':''));
          a.setAttribute('href',target);li.append(a);ul.append(li);
        }
        article.append(ul);
      }
    }
    if (r.undated) article.append(make('small',r.undated+' observations did not have a valid date for comparison.'));
    section.append(article);
  }
  return section;
}
