'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {reconcile,load}=require('../scripts/reconcile_storage_coverage.js');
const root=require('node:path').resolve(__dirname,'..');
const input=load(root);
const output=reconcile(input);
const clone=x=>JSON.parse(JSON.stringify(x));
test('pinned full register, layers and receipt counts',()=>{assert.equal(output.register_entries,176);assert.equal(output.additional_national_entries,6);assert.equal(output.archive_totals.payload_files,230);assert.equal(output.archive_totals.source_observations,118053548);assert.equal(output.archive_totals.derived_enrollment_corroboration_rows,40709);assert.equal(output.archive_totals.payload_bytes,10961430707);});
test('ownership and restricted screening states',()=>{assert.equal(output.sources.find(x=>x.id==='FS-049').evidence[0].observations,21734);assert.equal(output.sources.find(x=>x.id==='FS-050').evidence[0].observations,18763);assert.equal(output.sources.find(x=>x.id==='FS-009').evidence[0].observations,16646);assert.equal(output.sources.find(x=>x.id==='FS-060').qualification,'bounded_award_page_qualification');});
for(const [name,mutate] of [['duplicate receipt',d=>d.inventory.receipts.push(d.inventory.receipts[0])],['extension drift',d=>d.extension.source_log_results['FS-036'].rows++],['total drift',d=>d.inventory.totals.payload_bytes++],['unknown overlay',d=>d.overlay.sources['FS-999']={keys:['nppes-monthly']}],['unmapped core',d=>d.coverage.additional_qualified_datasets[0].adapter='nonexistent']])test(name,()=>{const d=clone(input);mutate(d);assert.throws(()=>reconcile(d));});

test('FS-039 private scope and persisted reconciliation match',()=>{const row=output.sources.find(x=>x.id==='FS-039');assert.equal(row.qualification,'private_organizational_projection_qualified');assert.equal(row.storage,'private_archive_partial');assert.equal(row.evidence[0].observations,71270);assert.equal(output.register_storage_counts.no_pinned_source_projection,125);const {baseline_commit,input_git_blob_shas,offline_validation_checks,...saved}=require('../docs/storage_coverage_reconciliation_20261126.json');assert.deepEqual(output,saved);});

test('FS-041 structural screening does not imply private archive retention',()=>{const row=output.sources.find(x=>x.id==='FS-041');assert.equal(row.historical_status,'aggregate_screening_qualified');assert.equal(row.qualification,'aggregate_screening_qualified');assert.equal(row.storage,'no_pinned_source_projection');assert.deepEqual(row.evidence,[]);assert.equal(output.discovery_only_entries,115);});

test('FS-042 separate quality grains are not a private archive',()=>{const row=output.sources.find(x=>x.id==='FS-042');assert.equal(row.qualification,'aggregate_screening_qualified');assert.equal(row.storage,'no_pinned_source_projection');assert.deepEqual(row.evidence,[]);});

test('FS-043 provider linkage is partial and not a private quality archive',()=>{const row=output.sources.find(x=>x.id==='FS-043');assert.equal(row.qualification,'partial_structural_qualification');assert.equal(row.storage,'no_pinned_source_projection');assert.deepEqual(row.evidence,[]);});

test('FS-010 structural workbook qualification does not imply a private source projection',()=>{const row=output.sources.find(x=>x.id==='FS-010');assert.equal(row.historical_status,'partial_structural_qualification');assert.equal(row.qualification,'partial_structural_qualification');assert.equal(row.storage,'no_pinned_source_projection');assert.deepEqual(row.evidence,[]);});

test('FS-082 historical national benchmarks do not imply retained facility rows',()=>{const row=output.sources.find(x=>x.id==='FS-082');assert.equal(row.historical_status,'aggregate_screening_qualified');assert.equal(row.qualification,'aggregate_screening_qualified');assert.equal(row.storage,'no_pinned_source_projection');assert.deepEqual(row.evidence,[]);});

test('IRS selection archived without site ownership inference',()=>{const row=output.sources.find(x=>x.id==='FS-053');assert.equal(row.storage,'private_archive_partial');assert.equal(row.qualification,'private_organizational_projection_qualified');assert.equal(row.evidence[0].observations,65588);assert.equal(row.public_row_redistribution,'not_granted_by_private_archive');});

test('supplemental discoveries preserve the original register and do not imply acquisition',()=>{assert.equal(output.register_entries,176);assert.equal(output.supplemental_discovery_entries,4);assert.deepEqual(output.supplemental_discovery_sources.map(x=>x.id),['FS-177','FS-178','FS-179','FS-180']);assert.ok(output.supplemental_discovery_sources.every(x=>x.storage==='no_pinned_source_projection'&&x.classification==='NOT STARTED'));assert.equal(output.archive_totals.payload_files,230);});
test('reject false supplemental acquisition or original ID collision',()=>{for(const mutate of [d=>d.register.supplemental_discovery_queue.sources[0].archive_receipt='invented',d=>d.register.supplemental_discovery_queue.sources[0].id='FS-004']){const d=clone(input);mutate(d);assert.throws(()=>reconcile(d));}});

test('new fixed-site archive preserves historical screening and privacy limitations',()=>{const row=output.sources.find(x=>x.id==='FS-009');assert.equal(row.historical_status,'aggregate_screening_qualified');assert.equal(row.qualification,'private_fixed_site_projection_qualified');assert.equal(row.storage,'private_archive_partial');assert.equal(row.evidence[0].observations,16646);assert.equal(row.public_row_redistribution,'not_granted_by_private_archive');});

test('both annual IRS filing indexes remain partial source coverage without XML or site inference',()=>{const row=output.sources.find(x=>x.id==='FS-052');assert.equal(row.qualification,'private_filing_index_projection_qualified');assert.equal(row.storage,'private_archive_partial');assert.equal(row.evidence.length,2);assert.deepEqual(row.evidence.map(x=>x.observations),[12953,19463]);assert.match(row.limit,/No taxpayer names, DLN, return XML, Schedule H presence/);assert.equal(row.public_row_redistribution,'not_granted_by_private_archive');});

test('geographic archives have distinct source and derived grains',()=>{const c=output.sources.find(x=>x.id==='FS-080'),f=output.sources.find(x=>x.id==='FS-084');assert.equal(c.evidence[0].kind,'derived');assert.equal(c.evidence[0].observations,5202);assert.equal(f.evidence[0].kind,'publisher');assert.equal(f.evidence[0].observations,3232);assert.equal(output.archive_totals.derived_candidate_observations,28722);assert.equal(output.sources.find(x=>x.id==='FS-015').blocked,true);assert.match(c.limit,/Not verified buildings/);assert.match(f.limit,/No facility link/);});
