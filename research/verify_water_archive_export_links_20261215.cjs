// node research/verify_water_archive_export_links_20261215.cjs PATH_TO_EXACT_CANDIDATE_JS PATH_TO_RESTORED_WEB_WATER_HISTORY
// Offline parity only; the actual browser suite remains separately required.
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(process.argv[2],'utf8');
const f=source.slice(source.indexOf('const distributionArchiveEdition='),source.indexOf('function waterSource(d,id)'));
const h=source.slice(source.indexOf('const distributionMonths='),source.indexOf('function waterOutbreaks('));
const lookup=source.slice(source.indexOf('function distributionSelection('),source.indexOf('function cityPermitIndex('));
const names=process.argv[3];const actual=['row','sampledatetime','borough','sample_type','analyte','final','units','resultstatus'];
const r=(month,num)=>['row-safe~'+num,month+'-01T02:00:00.000',null,'Prefinished','Turbidity',0.04,'NTU','Done'];
const september={columns:{'FS-184':actual},sources:{'FS-184':{dataset:'bkwf-xfky',finished:'2026-11-10T01:02:03Z',rows_updated_utc:'2026-11-09T20:16:14+00:00'}}};
const context=vm.createContext({URL,location:{origin:'https://jeremyhennessy.github.io',pathname:'/FacilitySignal/product/'},distributionBoundary:'Not a facility result',waterPin:{sha:'b'.repeat(64)},buildingScopes:{},waterRoute:p=>'#commercial?'+new URLSearchParams({context:'building-water',...p}),exact:async(path,digest)=>{const month=path.slice(-12,-5);if(names){const bytes=fs.readFileSync(names+'/'+month+'.json');assert.equal(require('node:crypto').createHash('sha256').update(bytes).digest('hex'),digest);return JSON.parse(bytes);}
 const len=vm.runInContext('distributionMonths['+JSON.stringify(month)+'][1]',context);return {source:'FS-184',dataset:'bkwf-xfky',month,rows:Array.from({length:len},(_,i)=>r(month,i)),columns:actual};},need:(b,msg)=>{if(!b)throw Error(msg);},csv:(filename,rows)=>{context.rows=rows;}});
vm.runInContext(f+'\n'+h+'\n'+lookup,context);
(async()=>{
 const months=vm.runInContext('Object.keys(distributionMonths)',context);let count=0, entire=0;
 for(const month of months){
  context.d=september;context.month=month;
  const edition=await vm.runInContext('historicalDistribution(d,{month})',context);
  context.bd=edition;const [row1,row2]=edition.distribution;context.records=[row1,row2];
  vm.runInContext('waterExport(bd,"FS-184",records)',context);
  const [header,...data]=JSON.parse(JSON.stringify(context.rows));
  assert.deepEqual(header.slice(-4),['collection_month','publisher_edition','archive_captured_utc','record_url']);
  for(const [i,row] of data.entries()){
   assert.deepEqual(row.slice(-4,-1),[month,'2026-11-09','2026-12-15T12:14:09.294172+00:00']);
   assert.equal(row[11],edition.measurementDigest); const u=new URL(row.at(-1));
   assert.equal(u.pathname,'/FacilitySignal/product/');assert.equal(u.search,'');
   const a=new URLSearchParams(u.hash.split('?')[1]); assert.equal(a.get('view'),'supply');assert.equal(a.get('month'),month);assert.equal(a.get('record'),context.records[i][0]);assert.equal(a.get('pack'),edition.measurementDigest);
   context.params=Object.fromEntries(a);context.mapped=edition.distribution.slice(0,2).map(s=>({row:s[0]}));
   assert.equal(vm.runInContext('distributionSelection(mapped,params,bd.measurementDigest).row',context),context.records[i][0]);
   assert.throws(()=>vm.runInContext('distributionSelection(mapped,{...params,pack:"nope"},bd.measurementDigest)',context),/edition or identifier/);
   count++;
  }
  context.records=edition.distribution;vm.runInContext('waterExport(bd,"FS-184",records)',context);
  for(let i=1;i<context.rows.length;i++){ const v=context.rows[i], u=new URL(v.at(-1)), params=new URLSearchParams(u.hash.split('?')[1]); assert.equal(v[0],params.get('record'));assert.equal(v[0],edition.distribution[i-1][0]);assert.equal(v[1].slice(0,7),month);assert.equal(v.at(-4),month);assert.equal(params.get('month'),month);assert.equal(params.get('pack'),edition.measurementDigest);assert.equal(u.search,'');entire++; }
 }
 context.records=[r('2026-09',0)];
 vm.runInContext('waterExport(d,"FS-184",records)',context);
 const [h,s]=JSON.parse(JSON.stringify(context.rows));
 assert.deepEqual(h.slice(-5),['source_dataset','source_updated_utc','building_lot','evidence_sha256','scope']);
 assert.equal(s[11],'b'.repeat(64));
 await assert.rejects(vm.runInContext('historicalDistribution(d,{month:"2026-09"})',context),/Unknown distribution month/);
 process.stdout.write(JSON.stringify({months:months.length,allRealExportRows:entire,records:count,rejectedDigest:count,preservedSeptember:true}));
})().catch(e=>{console.error(e);process.exitCode=1;});