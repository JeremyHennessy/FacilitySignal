import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const [oldPath, candidatePath, sourcePath] = process.argv.slice(2);
const {manifest, jurisdictions, shards} = JSON.parse(readFileSync(sourcePath, 'utf8'));
const hptSource = manifest.source.source_sha256;
const pick = (code, fn) => {
  const start = code.indexOf('function ' + fn + '(');
  assert.notEqual(start, -1, fn);
  if (code[start - 1] === ' ') throw Error('Unexpected extraction ' + fn);
  const m = /\n(?:async )?function /.exec(code.slice(start + 1));
  assert.ok(m, fn);
  return code.slice(start, start + m.index + 1);
};
function load(path, candidate) {
  const code = readFileSync(path, 'utf8');
  const names = ['route', 'hospitalBriefHptRows',
    ...(candidate ? ['hptExactActionSelection', 'hptExactActionHref', 'hptExactActionRow'] : [])];
  return vm.runInNewContext(names.map(n => pick(code, n)).join('\n') + '\n;({' + names.join(',') + '})', {
    URLSearchParams, hptSource, baseline: {manifest: {jurisdictions}},
    need(ok, msg) { if (!ok) throw Error(msg); },
    fiscalDate(value) { return typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value); },
    // Only the four unchanged summary rows call this helper; attributes of the
    // independently evaluated latest-date link never use this sentinel.
    nursingBriefHref() { return '<unchanged timeline helper>'; }
  });
}
const old = load(oldPath, false), now = load(candidatePath, true);
const cases = new Map(), facility = new Map(), ambiguity = new Map(), ordinals = new Set();
const ids = [...Object.keys(shards).sort()];
const exactWrongState = st => ids[0] === st ? ids[1] : ids[0];
const altCase = i => i === '1' ? '2' : '1';
const params = link => new URLSearchParams(link.split('?', 2)[1]);
const matches = (key, x) => { const [s, c] = key.split('/'); return x[6] === s && x[2] === c; };
const relationCounts = {unmatched: 0, ambiguous: 0, matched: 0};
let fullChecks = 0, negativeChecks = 0, positiveSameCase = 0;
for (const st of ids) {
  const rows = shards[st];
  assert.equal(rows.length, manifest.shards[st].rows);
  for (const row of rows) {
    assert.equal(row[6].trim().toUpperCase(), st);
    assert.ok(!ordinals.has(row[0]));
    ordinals.add(row[0]);
    const k = st + '/' + row[2];
    if (!cases.has(k)) cases.set(k, []);
    cases.get(k).push(row);
    const l = row[13].length;
    relationCounts[l === 0 ? 'unmatched' : l === 1 ? 'matched' : 'ambiguous']++;
    for (const provider of l === 1 ? row[13] : []) {
      const id = provider.join('/');
      if (!facility.has(id)) facility.set(id, []);
      facility.get(id).push(row);
    }
    if (l > 1) for (const provider of row[13]) {
      const id = provider.join('/');
      if (!ambiguity.has(id)) ambiguity.set(id, []);
      ambiguity.get(id).push(row);
    }

    const href = now.hptExactActionHref(row), target = now.hptExactActionSelection(href);
    assert.deepEqual({...target}, {state: st, caseId: row[2], ordinal: row[0], edition: hptSource});
    assert.equal(now.hptExactActionRow(rows, target), row);
    fullChecks++;
    const withParam = (key, value) => {
      const q = params(href); q.set(key, value); return '#hpt-enforcement?' + q.toString();
    };
    const wrongCase = now.hptExactActionSelection(withParam('case', altCase(row[2])));
    assert.equal(now.hptExactActionRow(rows, wrongCase), null);
    const wrongState = now.hptExactActionSelection(withParam('state', exactWrongState(st)));
    assert.equal(now.hptExactActionRow(shards[wrongState.state], wrongState), null);
    assert.throws(() => now.hptExactActionSelection(withParam('edition','0'.repeat(64))), /No broader lookup/);
    assert.throws(() => now.hptExactActionSelection(href+'&ordinal='+row[0]), /No broader lookup/);
    negativeChecks += 4;
  }
}

let multipleCases = 0, sameDateTies = 0, exposedOtherRows = 0, dateUnavailable = 0;
let unaffectedDated = 0, unresolvedOnly = 0, maxCaseRows = 0;
for (const [k, rows] of cases) {
  maxCaseRows = Math.max(maxCaseRows, rows.length);
  if (rows.length < 2) continue;
  multipleCases++;
  // An explicitly different valid ordinal in the same case must identify
  // that second action, not silently stick to the first or return all.
  const target = now.hptExactActionSelection(now.hptExactActionHref(rows[1]));
  assert.ok(rows.every(row => matches(k, row)));
  assert.equal(now.hptExactActionRow(shards[target.state], target), rows[1]);
  positiveSameCase++;
}
for (const [id, assigned] of facility) {
  const [source, state, ccn] = id.split('/');
  const unresolved = ambiguity.get(id) ?? [];
  const rec = {source, state, ccn}, data = {manifest, assigned, unresolved};
  const older = old.hospitalBriefHptRows(rec, data), newer = now.hospitalBriefHptRows(rec, data);
  assert.equal(older.length, 5);
  assert.equal(newer.length, 5);
  for (let i = 0; i < 4; i++) assert.deepEqual({...newer[i]}, {...older[i]});
  const prior = older[4], next = newer[4];
  assert.deepEqual({...next, href:prior.href}, {...prior});
  // Use an independent ordering, not the runtime's reduce.
  const dated = assigned.filter(row => row[10] !== null)
    .slice().sort((a,b)=>b[10].localeCompare(a[10]) || a[0]-b[0]);
  if (!dated.length) {
    dateUnavailable++;
    assert.equal(next.value, null); assert.equal(next.href, prior.href);
    assert.equal(now.hptExactActionSelection(next.href), null);
    continue;
  }
  const selected = dated[0];
  if (dated[1]?.[10] === selected[10]) sameDateTies++;
  assert.equal(next.value, selected[10]);
  const lookup = now.hptExactActionSelection(next.href);
  assert.equal(now.hptExactActionRow(shards[state], lookup), selected);
  assert.equal(params(prior.href).get('case'), selected[2]);
  assert.equal(now.hptExactActionSelection(prior.href), null);
  const same = cases.get(state+'/'+selected[2]);
  if (same.length > 1) exposedOtherRows++; else unaffectedDated++;
}
for(const [id, unresolved] of ambiguity) {
  if (facility.has(id)) continue;
  unresolvedOnly++;
  const [source,state,ccn]=id.split('/');
  const rows=now.hospitalBriefHptRows({source,state,ccn},{manifest,assigned:[],unresolved});
  assert.equal(rows[0].value,null); assert.equal(rows[3].value,unresolved.length); assert.equal(rows[4].value,null);
  assert.equal(now.hptExactActionSelection(rows[4].href),null);
}
assert.equal(ordinals.size,13355);
assert.equal(cases.size,8038);
assert.equal(facility.size,962);
assert.equal(exposedOtherRows,462);
assert.equal(unaffectedDated,357);
assert.equal(dateUnavailable,143);
assert.equal(sameDateTies,0);
assert.deepEqual(relationCounts,{unmatched:10837,ambiguous:3,matched:2515});
console.log(JSON.stringify({source:hptSource,shards:ids.length,exactRoundTrips:fullChecks,negativeChecks,
  multipleCases,positiveSameCase,maxCaseRows,candidateProviders:facility.size,
  briefExactNeeded:exposedOtherRows,briefPreviouslyUnambiguous:unaffectedDated,briefDateUnavailable:dateUnavailable,
  sameDateTies,unresolvedOnly,relations:relationCounts,browserQualified:false},null,2));
