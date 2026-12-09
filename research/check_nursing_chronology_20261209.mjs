import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const source=fs.readFileSync(process.argv[2]??new URL('../product/product.js',import.meta.url),'utf8');
const lookup=(p)=>source.split('\n').find(l=>l.startsWith(p));
const api=vm.runInNewContext(['const nursingRegulatoryPin=','const nursingRegulatorySources=','const nursingRegulatoryOrder=','const exactObjectKeys=','function fiscalDate(','function need('].map(lookup).join('\n')+'\n'+
 source.slice(source.indexOf('const nursingDateAxes='),source.indexOf('function nursingDateContextExportRows('))+
 source.slice(source.indexOf('const nursingChronologyAxes='),source.indexOf('function nursingChronologyPanel('))+
 '\n({nursingChronologyFilter,nursingChronologySelection,nursingChronologyExportRows,nursingRegulatorySources,nursingRegulatoryOrder})');
const filter=api.nursingChronologyFilter,f=Object.fromEntries(Array.from(api.nursingRegulatoryOrder,k=>[k,[]]));
const add=(k,values)=>f[k].push(api.nursingRegulatorySources[k][4].map(n=>values[n]??null));
let tests=0;
for(const req of [{nc_from:'2023-02-29'},{nc_from:null},{nc_from:'2027-01-01',nc_to:'2026-12-31'},{nc_axis:'survey_summary:survey_date'},{nc_page:'01'},{nc_page:'1e2'},{nc_page:'999999999'},{nc_mode:'all'},{nc_mode:'undated',nc_to:'2025-02-28'},{nc_mode:'undated',nc_from:'2025-02-28'}]){assert.equal(filter(req),null);tests++;}
for(const req of [{},{nc_from:'2024-02-29'},{nc_mode:'undated'},{nc_axis:'penalties:reported_payment_denial_start'},{nc_page:'99999999'}]){assert(filter(req));tests++;}
add('survey_dates',{survey_date:'2025-06-20',source_ordinal:7});
add('health_citations',{survey_date:'2025-06-20',reported_correction_date:'2025-06-25',tag:'F0600'});
add('fire_citations',{survey_date:'2025-06-20',reported_correction_date:'verbatim',tag:'K0281'});
add('survey_summary',{health_survey_date:'2025-06-20',fire_survey_date:'2025-06-20'});
add('penalties',{penalty_date:'2025-06-20',reported_payment_denial_start:'2025-07-03'});
const plain=x=>JSON.parse(JSON.stringify(x)),sel=(t,r=f)=>api.nursingChronologySelection(r,filter(t));
const key=x=>[x.date,x.axis[0],x.axis[1],x.position];
assert.deepEqual(plain(sel({nc_from:'2025-06-20',nc_to:'2025-06-20'}).rows.map(key)),[
 ['2025-06-20','survey_dates','survey_date',1],['2025-06-20','health_citations','survey_date',1],
 ['2025-06-20','fire_citations','survey_date',1],['2025-06-20','survey_summary','health_survey_date',1],
 ['2025-06-20','survey_summary','fire_survey_date',1],['2025-06-20','penalties','penalty_date',1]
]);tests++;
assert.deepEqual(plain(sel({nc_mode:'undated'}).rows.map(key)),[[null,'fire_citations','reported_correction_date',1]]);tests++;
assert.equal(sel({}).missing,1);tests++;
assert.equal(sel({}).rows[0].date,'2025-07-03');tests++;
assert.equal(sel({nc_axis:'survey_summary:fire_survey_date'}).rows.length,1);tests++;
assert.equal(sel({nc_from:'2020-01-01',nc_to:'2020-12-31'}).rows.length,0);tests++;
for(let i=0;i<29;i++)add('fire_citations',{survey_date:'2025-06-20',tag:'K0281'});
const historic=sel({nc_axis:'fire_citations:survey_date'}).rows;
assert.equal(historic[24].contextPage,1);assert.equal(historic[25].contextPage,2);assert.equal(historic[25].position,26);tests+=3;
const csv=api.nursingChronologyExportRows({ccn:'335148',state:'NY'},{release:'2026-10-28'},sel({nc_mode:'undated',nc_axis:'fire_citations:reported_correction_date'}).rows);
const row=Object.fromEntries(csv[0].map((k,i)=>[k,csv[1][i]]));
assert.equal(row.retained_date_literal,'verbatim');assert.equal(row.date_qualification,'missing_or_uninterpreted');
assert.equal(JSON.parse(row.retained_source_row_json).reported_correction_date,'verbatim');
assert.equal(row.dataset_id,'ifjz-ge4w');assert.equal(row.association,'exact_ccn_state');assert.equal(row.retained_pack_position,1);tests+=6;
assert.throws(()=>sel({},{}),/Invalid regulatory date-context families/);tests++;
const fixtures=process.argv[3]?JSON.parse(fs.readFileSync(process.argv[3],'utf8')):[];
for(const {records,expectedDated,expectedUndated} of fixtures){
 assert.deepEqual(plain(sel({},records).rows.map(key)),expectedDated);
 assert.deepEqual(plain(sel({nc_mode:'undated'},records).rows.map(key)),expectedUndated);
}
console.log(JSON.stringify({status:'PASS',cases:tests,providerFixtures:fixtures.length}));
