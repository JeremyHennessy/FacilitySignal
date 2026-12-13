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
