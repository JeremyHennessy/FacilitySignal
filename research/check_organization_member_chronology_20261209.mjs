import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const src=fs.readFileSync(process.argv[2]??new URL('../product/product.js',import.meta.url),'utf8');
const line=(p)=>src.split('\n').find(l=>l.startsWith(p));
const section=(a,b)=>{const i=src.indexOf(a),j=src.indexOf(b,i);assert(i>=0&&j>i);return src.slice(i,j);};
const code=['function need(','function fiscalDate(','const nursingRegulatoryPin=','const nursingRegulatorySources=','const nursingRegulatoryOrder=','const exactObjectKeys='].map(line).join('\n')+'\n'+section('const nursingDateAxes=','function nursingDateContextExportRows(')+section('const nursingChronologyAxes=','function nursingChronologyPanel(')+section('function organizationDateScope(','function organizationDatesPanel(');
const a=vm.runInNewContext(code+'\n({organizationDateScope,organizationDateCounts,organizationDateExport,nursingChronologySelection,nursingChronologyAxes,nursingRegulatorySources,nursingRegulatoryOrder,nursingDateAxisKey})');
const record=Object.fromEntries(a.nursingRegulatoryOrder.map(x=>[x,[]]));
const vals=['2024-02-29',null,'2025-02-29','2025-02-28','2026-03-13','2026-03-13','2026-03-14','','08/14/2026','2051-01-01'];
for(const name of a.nursingRegulatoryOrder)for(let i=0;i<31;i++){const fields=a.nursingRegulatorySources[name][4];record[name].push(fields.map((_,j)=>vals[(i*13+j*19)%vals.length]));}
const ref={ccn:'335148',state:'NY',name:'Synthetic identity test'};
let checks=0;
for(const axis of a.nursingChronologyAxes){
 const od_axis=a.nursingDateAxisKey(axis);
 for(const query of [{},{od_from:'2024-02-29'},{od_to:'2024-02-29'},{od_from:'2026-03-13',od_to:'2026-03-13'},{od_from:'2026-03-13',od_to:'2051-01-01'},{od_mode:'undated'}]){
  const scope=a.organizationDateScope({od_axis,...query});assert(scope);
  const x=a.organizationDateCounts(record,scope),y=a.nursingChronologySelection(record,scope);
  assert.equal(x.matching,y.rows.length);assert.equal(x.missing,y.missing);assert.equal(x.retained,record[axis[0]].length);
  const [header,one]=a.organizationDateExport({id:'507',name:'Synthetic group'},{state:ref.state},scope,[{provider:ref,date:x}]);
  const row=Object.fromEntries(header.map((k,i)=>[k,one[i]]));
  assert.equal(row.directory_state,ref.state);assert.equal(row.directory_ccn,ref.ccn);assert.equal(row.reported_jurisdiction_scope,ref.state);assert.equal(row.date_reference_field,axis[1]);
  assert.equal(row.dataset_id,a.nursingRegulatorySources[axis[0]][0]);assert.equal(row.association,a.nursingRegulatorySources[axis[0]][2]);assert.equal(row.date_qualification,scope.mode==='undated'?'missing_or_uninterpreted':'calendar_date');
  assert.equal(row.matching_date_references,x.matching);assert.equal(row.inclusive_from,scope.from);assert.equal(row.inclusive_through,scope.to);
  checks++;
 }
 const none={...record,[axis[0]]:[]};
 const v=a.organizationDateCounts(none,a.organizationDateScope({od_axis}));assert.equal(v.matching,0);assert.equal(v.missing,0);assert.equal(v.retained,0);checks++;
 const wrong={...record,[axis[0]]:[[null]]};
 assert.throws(()=>a.organizationDateCounts(wrong,a.organizationDateScope({od_axis})),/Unqualified/);checks++;
}
for(const bad of [{od_axis:'unknown'},{od_from:'2025-02-29'},{od_from:'2026-01-01',od_to:'2025-01-01'},{od_mode:'undated',od_to:'2025-01-01'},{od_page:'1.5'}]){
 assert.equal(a.organizationDateScope(bad),null);checks++;
}
let memberCases=0;
if(process.argv[3]){
 const x=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
 for(const [id,p,expected] of x.cases){
  const r=a.organizationDateCounts(x.records[id],a.organizationDateScope(p));
  for(const k in expected)assert.equal(r[k],expected[k],JSON.stringify({id,p,k}));
  memberCases++;
 }
 assert.equal(memberCases,1080);
}
console.log(JSON.stringify({status:'PASS',checks,axes:a.nursingChronologyAxes.length,memberCases}));
