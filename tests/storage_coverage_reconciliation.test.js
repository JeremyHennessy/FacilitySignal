'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {reconcile,load}=require('../scripts/reconcile_storage_coverage.js');
const root=require('node:path').resolve(__dirname,'..');
const input=load(root);
const output=reconcile(input);
const clone=x=>JSON.parse(JSON.stringify(x));
test('pinned full register, layers and receipt counts',()=>{assert.equal(output.register_entries,176);assert.equal(output.additional_national_entries,6);assert.equal(output.archive_totals.payload_files,276);assert.equal(output.archive_totals.source_observations,118162346);assert.equal(output.archive_totals.derived_enrollment_corroboration_rows,40709);assert.equal(output.archive_totals.payload_bytes,10973894330);});
test('ownership and restricted screening states',()=>{assert.equal(output.sources.find(x=>x.id==='FS-049').evidence[0].observations,21734);assert.equal(output.sources.find(x=>x.id==='FS-050').evidence[0].observations,18763);assert.equal(output.sources.find(x=>x.id==='FS-009').evidence[0].observations,16646);assert.equal(output.sources.find(x=>x.id==='FS-060').qualification,'private_contract_award_cohort_qualified');});
for(const [name,mutate] of [['duplicate receipt',d=>d.inventory.receipts.push(d.inventory.receipts[0])],['extension drift',d=>d.extension.source_log_results['FS-036'].rows++],['total drift',d=>d.inventory.totals.payload_bytes++],['unknown overlay',d=>d.overlay.sources['FS-999']={keys:['nppes-monthly']}],['unmapped core',d=>d.coverage.additional_qualified_datasets[0].adapter='nonexistent']])test(name,()=>{const d=clone(input);mutate(d);assert.throws(()=>reconcile(d));});

test('FS-039 private scope and persisted reconciliation match',()=>{const row=output.sources.find(x=>x.id==='FS-039');assert.equal(row.qualification,'private_organizational_projection_qualified');assert.equal(row.storage,'private_archive_partial');assert.equal(row.evidence[0].observations,71270);assert.equal(output.register_storage_counts.no_pinned_source_projection,120);const {baseline_commit,input_git_blob_shas,offline_validation_checks,...saved}=require('../docs/storage_coverage_reconciliation_20261126.json');assert.deepEqual(output,saved);});

test('FS-041 structural screening does not imply private archive retention',()=>{const row=output.sources.find(x=>x.id==='FS-041');assert.equal(row.historical_status,'aggregate_screening_qualified');assert.equal(row.qualification,'aggregate_screening_qualified');assert.equal(row.storage,'no_pinned_source_projection');assert.deepEqual(row.evidence,[]);assert.equal(output.discovery_only_entries,108);});

test('FS-042 separate quality grains are not a private archive',()=>{const row=output.sources.find(x=>x.id==='FS-042');assert.equal(row.qualification,'aggregate_screening_qualified');assert.equal(row.storage,'no_pinned_source_projection');assert.deepEqual(row.evidence,[]);});

test('FS-043 provider linkage is partial and not a private quality archive',()=>{const row=output.sources.find(x=>x.id==='FS-043');assert.equal(row.qualification,'partial_structural_qualification');assert.equal(row.storage,'no_pinned_source_projection');assert.deepEqual(row.evidence,[]);});

test('FS-010 structural workbook qualification does not imply a private source projection',()=>{const row=output.sources.find(x=>x.id==='FS-010');assert.equal(row.historical_status,'partial_structural_qualification');assert.equal(row.qualification,'partial_structural_qualification');assert.equal(row.storage,'no_pinned_source_projection');assert.deepEqual(row.evidence,[]);});

test('FS-082 historical national benchmarks do not imply retained facility rows',()=>{const row=output.sources.find(x=>x.id==='FS-082');assert.equal(row.historical_status,'aggregate_screening_qualified');assert.equal(row.qualification,'aggregate_screening_qualified');assert.equal(row.storage,'no_pinned_source_projection');assert.deepEqual(row.evidence,[]);});

test('IRS selection archived without site ownership inference',()=>{const row=output.sources.find(x=>x.id==='FS-053');assert.equal(row.storage,'private_archive_partial');assert.equal(row.qualification,'private_organizational_projection_qualified');assert.equal(row.evidence[0].observations,65588);assert.equal(row.public_row_redistribution,'not_granted_by_private_archive');});

test('supplemental discoveries preserve the original register and do not imply acquisition',()=>{assert.equal(output.register_entries,176);assert.equal(output.supplemental_discovery_entries,4);assert.deepEqual(output.supplemental_discovery_sources.map(x=>x.id),['FS-177','FS-178','FS-179','FS-180']);assert.ok(output.supplemental_discovery_sources.every(x=>x.storage==='no_pinned_source_projection'&&x.classification==='NOT STARTED'));assert.equal(output.archive_totals.payload_files,276);});
test('reject false supplemental acquisition or original ID collision',()=>{for(const mutate of [d=>d.register.supplemental_discovery_queue.sources[0].archive_receipt='invented',d=>d.register.supplemental_discovery_queue.sources[0].id='FS-004']){const d=clone(input);mutate(d);assert.throws(()=>reconcile(d));}});

test('new fixed-site archive preserves historical screening and privacy limitations',()=>{const row=output.sources.find(x=>x.id==='FS-009');assert.equal(row.historical_status,'aggregate_screening_qualified');assert.equal(row.qualification,'private_fixed_site_projection_qualified');assert.equal(row.storage,'private_archive_partial');assert.equal(row.evidence[0].observations,16646);assert.equal(row.public_row_redistribution,'not_granted_by_private_archive');});

test('both annual IRS filing indexes remain partial source coverage without XML or site inference',()=>{const row=output.sources.find(x=>x.id==='FS-052');assert.equal(row.qualification,'private_filing_index_projection_qualified');assert.equal(row.storage,'private_archive_partial');assert.equal(row.evidence.length,2);assert.deepEqual(row.evidence.map(x=>x.observations),[12953,19463]);assert.match(row.limit,/No taxpayer names, DLN, return XML, Schedule H presence/);assert.equal(row.public_row_redistribution,'not_granted_by_private_archive');});

test('geographic archives have distinct source and derived grains',()=>{const c=output.sources.find(x=>x.id==='FS-080'),f=output.sources.find(x=>x.id==='FS-084');assert.equal(c.evidence[0].kind,'derived');assert.equal(c.evidence[0].observations,5202);assert.equal(f.evidence[0].kind,'publisher');assert.equal(f.evidence[0].observations,3232);assert.equal(output.archive_totals.derived_candidate_observations,28722);assert.equal(output.sources.find(x=>x.id==='FS-015').blocked,true);assert.match(c.limit,/Not verified buildings/);assert.match(f.limit,/No facility link/);});

test('FRS and award archive evidence remains limited and separately counted',()=>{const a=output.sources.find(x=>x.id==='FS-060'),f=output.sources.find(x=>x.id==='FS-062');assert.equal(a.evidence.length,2);assert.equal(a.evidence.reduce((n,x)=>n+x.observations,0),4486);assert.equal(f.evidence.find(x=>x.kind==='publisher').observations,420);assert.equal(f.evidence.find(x=>x.kind==='aggregate').screened_observations,10148395);assert.match(a.limit,/not spending transactions/);assert.match(f.limit,/not complete FRS/);assert.equal(output.sources.find(x=>x.id==='FS-112').evidence.length,0);});

test('new source receipts preserve historical grain',()=>{for(const [id,n] of [['FS-061',87866],['FS-065',118],['FS-066',12],['FS-105',11],['FS-116',6]]){const r=output.sources.find(x=>x.id===id);assert.equal(r.storage,'private_archive_partial');assert.equal(r.evidence.filter(x=>x.kind==='publisher').reduce((s,x)=>s+x.observations,0),n);assert.equal(r.public_row_redistribution,'not_granted_by_private_archive');if(id!=='FS-061')assert.equal(r.evidence.filter(x=>x.kind==='aggregate').length,2);}});

test('EPA WUI reference stays separate from facility observations',()=>{const row=output.additional_or_derived_receipts.find(x=>x.evidence.key==='epa-portfolio-manager-wui-2019-aggregate');assert.equal(row.storage,'aggregate');assert.equal(row.evidence.observations,0);assert.equal(row.evidence.screened_observations,3);assert.equal(output.archive_totals.aggregate_evidence_releases,15);});

test('USGS source structure candidates and denied OSHA access remain distinct',()=>{const u=output.sources.find(x=>x.id==='FS-019'),o=output.sources.find(x=>x.id==='FS-071');assert.equal(u.evidence[0].observations,974);assert.equal(u.qualification,'private_structure_candidate_projection_qualified');assert.equal(o.blocked,true);assert.equal(o.evidence.length,0);});

test('ICIS-Air historical program scope remains private',()=>{const row=output.sources.find(x=>x.id==='FS-067');assert.equal(row.storage,'private_archive_partial');assert.equal(row.evidence[0].observations,93);assert.equal(row.evidence[0].receipt_run,46504422092);assert.match(row.limit,/No confirmed site/);});

test('FS-044 publisher workbooks are structural only',()=>{const row=output.sources.find(x=>x.id==='FS-044');assert.equal(row.qualification,'partial_structural_qualification');assert.equal(row.storage,'no_pinned_source_projection');assert.deepEqual(row.evidence,[]);});

test('shared editions overlap and NC decisions remain source-native',()=>{for(const id of ['FS-062','FS-065','FS-066','FS-105','FS-116']){const r=output.sources.find(x=>x.id===id);assert.equal(r.evidence.filter(x=>x.kind==='aggregate').length,2);assert.equal(r.evidence.filter(x=>x.kind==='publisher').length,1);}const nc=output.sources.find(x=>x.id==='FS-120');assert.equal(nc.qualification,'private_con_decision_projection_qualified');assert.equal(nc.evidence[0].observations,121);assert.equal(nc.public_row_redistribution,'not_granted_by_private_archive');});

test("Florida licensure access denial is not archive evidence",()=>{const row=output.sources.find(x=>x.id==="FS-114");assert.equal(row.qualification,"blocked_publisher_access");assert.equal(row.storage,"no_pinned_source_projection");assert.equal(row.blocked,true);assert.deepEqual(row.evidence,[]);});

test("OSHA refreshed aggregate editions remain nonunique screened source rows",()=>{const x=output.sources.find(r=>r.id==="FS-070");assert.equal(x.evidence.length,2);assert.equal(x.evidence[1].screened_observations,18513154);assert.equal(x.evidence[1].observations,0);assert.match(x.limit,/overlap/);});

test('NC response edition is distinct and exact source FID overlap does not promote rows',()=>{const row=output.sources.find(x=>x.id==='FS-120');assert.deepEqual(row.evidence.map(x=>[x.key,x.observations]),[['nc-con-2026-decisions',121],['nc-con-2026-no-review-exemptions',246]]);assert.equal(row.public_row_redistribution,'not_granted_by_private_archive');});

test('ECHO annual emissions are separate from ICIS-Air and candidate-only',()=>{const r=output.sources.find(x=>x.id==='FS-063');assert.equal(r.storage,'private_archive_partial');assert.equal(r.evidence.filter(x=>x.kind==='publisher').length,1);assert.equal(r.evidence.find(x=>x.kind==='publisher').observations,14073);assert.match(r.limit,/27 native unit literals unqualified/);assert.equal(r.public_row_redistribution,'not_granted_by_private_archive');});

test('NC acute licensure is separate from original CON register',()=>{const r=output.additional_or_derived_receipts.find(x=>x.evidence.key==='nc-dhsr-acute-licensure-institutional');assert.equal(r.storage,'additional_private_publisher_projection');assert.equal(r.evidence.observations,276);assert.equal(output.register_entries,176);});

test('NC draft 2027 needs are separate from original CON register',()=>{const r=output.additional_or_derived_receipts.find(x=>x.evidence.key==='nc-smfp-2027-recommended-needs');assert.equal(r.storage,'additional_private_publisher_projection');assert.equal(r.evidence.observations,96);assert.equal(output.register_entries,176);});
