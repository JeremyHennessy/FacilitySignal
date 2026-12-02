// Reconcile immutable repository evidence; no network or private data reads.
'use strict';
const fs=require('node:fs');
const path=require('node:path');
const paths={
  "register": "research/facilitysignal_source_register_v0.2.json",
  "coverage": "research/coverage_status.json",
  "inventory": "research/azure_archive_inventory_20261126.json",
  "overlay": "research/private_source_register_receipt_map_20261126.json",
  "national": "research/snapshot_release_20261125.json",
  "expanded": "research/expanded_source_lock_20261126.json",
  "extension": "research/azure_extension_recovery_pin_20261126.json",
  "procurement": "research/procurement_awards_audit_20261126.json"
};
function reconcile(d){
 const check=(v,m)=>{if(!v)throw Error(m);};
 const sum=(arr,f)=>arr.reduce((n,x)=>n+f(x),0), unique=(arr,k)=>{const m=new Map();for(const x of arr){const v=k(x);check(!m.has(v),"duplicate "+v);m.set(v,x);}return m;};
 const digest=s=>typeof s==="string"&&/^[a-f0-9]{64}$/.test(s);
 const reg=unique(d.register.sources,x=>x.id),hist=unique(d.coverage.sources,x=>x.id),nat=unique(d.national.sources,x=>x.key),exp=unique(d.expanded.expanded_sources,x=>x.source_id);
 check(reg.size===hist.size&&[...reg.keys()].every(k=>hist.has(k)),"register/coverage membership mismatch");
 check(d.inventory.layers.length===2&&d.inventory.layers[0].key==="national"&&d.inventory.layers[1].key==="extension","unexpected archive layers");
 const [nl,el]=d.inventory.layers;
 const recs=d.inventory.receipts, byVersion=unique(recs,x=>x.key+"/"+x.source_sha256);
 for(const x of recs){check(digest(x.source_sha256)&&x.files.length===2&&new Set(x.files.map(f=>f.path)).size===2&&x.files.every(f=>digest(f.sha256)&&Number.isSafeInteger(f.bytes)&&f.bytes>0),"invalid receipt "+x.key);check(["publisher","supplemental_numeric","aggregate","derived","institutional_fields","evidence_bundle","enrollment_corroboration"].includes(x.kind),"unknown archive grain");}
 const kind=k=>recs.filter(x=>x.kind===k),t=d.inventory.totals;
 const derivedTotals={publisher_releases:nl.source_releases+el.source_releases+kind("publisher").length,source_observations:nl.observations+el.observations+sum([...kind("publisher"),...kind("supplemental_numeric")],x=>x.observations),supplemental_numeric_archives:kind("supplemental_numeric").length,supplemental_numeric_observations:sum(kind("supplemental_numeric"),x=>x.observations),derived_candidate_observations:sum(kind("derived"),x=>x.observations),aggregate_evidence_releases:kind("aggregate").length,aggregate_source_rows_screened:sum(kind("aggregate"),x=>x.screened_observations),payload_files:nl.files+el.files+sum(recs,x=>x.files.length),payload_bytes:nl.payload_bytes+el.payload_bytes+sum(recs,x=>sum(x.files,f=>f.bytes)),derived_institutional_observations:sum(kind("institutional_fields"),x=>x.observations),repository_data_evidence_files:sum(kind("evidence_bundle"),x=>x.tracked_data_file_count),repository_supplemental_data_files:sum(kind("evidence_bundle"),x=>x.supplemental_file_count)};
 if(kind("enrollment_corroboration").length)derivedTotals.derived_enrollment_corroboration_rows=sum(kind("enrollment_corroboration"),x=>x.observations);
 check(Object.keys(t).length===Object.keys(derivedTotals).length&&Object.entries(derivedTotals).every(([k,v])=>Number.isSafeInteger(v)&&v===t[k]),"archive total mismatch");
 check(nat.size===nl.source_releases&&sum([...nat.values()],x=>x.stored_rows)===nl.observations&&d.national.source_records_total===nl.observations,"national source lock mismatch");
 const extRows=[...exp.values()].filter(x=>x.scope==="ephemeral_projection");
 check(extRows.length===el.source_releases&&sum(extRows,x=>x.qualified_rows)===el.observations,"extension source lock mismatch");
 check(d.extension.release===el.release&&d.extension.base_release===nl.release,"extension release mismatch");
 for(const x of extRows){const p=d.extension.source_log_results[x.source_id];if(x.source_id==="FS-011"){check(!p,"FDA evidence scope changed; review mapping");continue;}check(p&&p.source_sha256===x.sha256&&p.rows===x.qualified_rows,"extension per-source mismatch "+x.source_id);}
 check(Object.keys(d.extension.source_log_results).length===extRows.length-1,"extension pin membership");
 const referenced=new Set(),usedNational=new Set(),usedExtension=new Set();
 const addReceipt=x=>{referenced.add(x.key+"/"+x.source_sha256);return {key:x.key,source_sha256:x.source_sha256,kind:x.kind,observations:x.observations,...(x.kind==="aggregate"?{screened_observations:x.screened_observations}:{}),receipt_run:x.run};};
 const core=(x,l,rows)=>({key:x.key,source_sha256:x.sha256,kind:"qualified_private_projection",observations:rows,layer:l.key,receipt_run:l.run});
 const overlays=d.overlay.sources;
 for(const id of Object.keys(overlays))check(reg.has(id),"unknown overlay source "+id);
 const sources=[...reg.values()].map(s=>{
   const h=hist.get(s.id),e=exp.get(s.id),o=overlays[s.id],n=nat.get(h.adapter);let storage="no_pinned_source_projection",evidence=[],limit=null,qualification=h.status;
   if(n&&h.status==="snapshot_qualified"){check(!usedNational.has(n.key),"duplicate national mapping");usedNational.add(n.key);storage="national_private_projection";evidence=[core(n,nl,n.stored_rows)];limit="Pinned source-native projection; not raw original or public row clearance.";}
   if(e&&e.scope==="ephemeral_projection"){check(!evidence.length,"overlapping core mapping");usedExtension.add(e.source_id);storage="extension_private_projection";evidence=[core(e,el,e.qualified_rows)];limit="Pinned private extension; prior ephemeral label is historical.";}
   if(s.id==="FS-023"){
     const hit=recs.filter(x=>x.key==="cms-qcor-cah-structured-fields");
     if(hit.length){check(hit.length===1&&hit[0].kind==="publisher"&&hit[0].observations===56226&&hit[0].source_sha256==="3155a2152874f5b89767de4834b6e500dcaeed78020a6350b6078c824089c386"&&storage==="extension_private_projection"&&evidence.length===1&&evidence[0].key==="qcor-cah"&&evidence[0].observations===56226,"CAH enrichment grain");evidence.push(addReceipt(hit[0]));qualification="private_cah_structured_projection_qualified";limit="Two retained CAH editions cover the same 56,226 reduced observations, not 112,452 distinct findings. The enriched structured edition retains reported state, survey type and tag code/type, with 2,349 unqualified survey-type values withheld. 1,326 exact historical hospital-directory candidate keys; no confirmed provider or property links. Memo rows are not citations. No correction fields, descriptions or narratives retained. Separate factual public projection and ten-family Blob delivery verified; private archival does not grant broader reuse.";}
   }
   if(o){check(!evidence.length,"overlay conflicts with core");const matched=recs.filter(x=>(o.keys||[]).includes(x.key)||(o.prefix&&x.key.startsWith(o.prefix)));check(matched.length&&(!o.keys||o.keys.every(k=>matched.some(x=>x.key===k))),"unresolved archive overlay "+s.id);storage=o.status;evidence=matched.map(addReceipt);limit=o.limit;if(o.qualification)qualification=o.qualification;}
   if(e&&e.scope==="aggregate_screening"){if(evidence.length){check(s.id==="FS-009"&&o?.qualification==="private_fixed_site_projection_qualified"&&evidence.every(x=>x.key==="hrsa-fixed-health-center-sites"&&x.kind==="publisher"),"aggregate-only scope conflict");}else{storage="aggregate_qualification_only";limit="Aggregate screening evidence; no source-row archive. Protected locations excluded.";}}
   if(s.id==="FS-060"){check(d.procurement.audit.sample_rows===100&&d.procurement.audit.retained_row_level_records===0&&digest(d.procurement.audit.response_sha256),"procurement scope drift");if(o){check(qualification==="private_contract_award_cohort_qualified"&&evidence.length>=2&&evidence.every(x=>x.kind==="publisher"&&x.key==="usaspending-federal-contract-awards"),"contract cohort scope drift");}else{qualification="bounded_award_page_qualification";limit="100-row diagnostic page; no retained award rows, site linkage, or active opportunity. No source archive pin.";}}
   const blocked=h.status.startsWith("blocked_");
   return {id:s.id,source:s.source,priority:s.priority,historical_status:h.status,qualification,storage,evidence,limit,blocked,raw_original_retention:"not_established_by_this_ledger",public_row_redistribution:"not_granted_by_private_archive"};
 });
 const additional=d.coverage.additional_qualified_datasets.map(h=>{const n=nat.get(h.adapter);check(n&&!usedNational.has(n.key),"additional national source mapping");usedNational.add(n.key);return {key:n.key,historical_status:h.status,storage:"national_private_projection",evidence:[core(n,nl,n.stored_rows)]};});
 check(usedNational.size===nat.size&&usedExtension.size===extRows.length,"unmapped core archive source");

 const stateCounts={};for(const s of sources)stateCounts[s.storage]=(stateCounts[s.storage]||0)+1;
 const discoveryOnly=sources.filter(x=>x.historical_status==="discovered_not_tested"&&x.evidence.length===0&&x.qualification==="discovered_not_tested").length;
 const discoveryQueue=d.register.supplemental_discovery_queue?.sources||[];
 const newIds=unique(discoveryQueue,x=>x.id);
 for(const [id,x] of newIds){check(!reg.has(id)&&/^FS-[0-9]{3}$/.test(id),"supplemental source conflicts with original "+id);check(x.discovery_status==="documented"&&x.ingestion_status==="not_tested"&&x.reuse_review==="pending"&&x.classification==="NOT STARTED"&&x.archive_receipt===null&&x.archived_observations===null&&typeof x.source_url==="string"&&x.source_url.startsWith("https://"),"unqualified supplemental discovery status "+id);}

 const supplementalSources=discoveryQueue.map(x=>{const base={id:x.id,source:x.source,priority:x.priority,qualification:x.ingestion_status,storage:"no_pinned_source_projection",classification:x.classification,source_url:x.source_url};if(x.id==="FS-181"){const hits=recs.filter(r=>r.key==="cms-public-certification-notices");if(!hits.length)return base;check(hits.length===1&&hits[0].kind==="publisher"&&hits[0].observations===382,"CMS notice supplemental grain");return {...base,qualification:"private_cms_public_notice_projection_qualified",storage:"private_archive_partial",classification:"PARTIAL",evidence:hits.map(addReceipt),limit:"Private historical legal-notice projection, 382 observations: one unresolved action, two unresolved identifier values and one missing state. Names and document contents excluded; no current certification, effective termination, confirmed property or public row redistribution.",public_row_redistribution:"not_granted_by_private_archive"};}if(x.id!=="FS-180")return base;const hits=recs.filter(r=>r.key==="epa-nei-2023-native-healthcare");if(!hits.length)return base;check(hits.length===1&&hits[0].kind==="publisher","NEI supplemental grain");return {...base,qualification:"private_native_nei_projection_qualified",storage:"private_archive_partial",classification:"PARTIAL",evidence:hits.map(addReceipt),limit:"Private native 2023 inventory observations only (NAICS 621–623); no provider or property relationship, qualified period, current risk or public row redistribution.",public_row_redistribution:"not_granted_by_private_archive"};});
 const supplemental=recs.filter(x=>!referenced.has(x.key+"/"+x.source_sha256)).map(x=>({storage:x.kind==="publisher"?"additional_private_publisher_projection":x.kind,evidence:addReceipt(x)}));
 check(referenced.size===byVersion.size,"supplemental coverage mismatch");
 return {format_version:1,scope:"Reconciliation of pinned repository evidence, not fresh Azure access or publisher/reuse approval. Register entries and receipt references overlap; never sum source-entry observations. No raw retention or public approval inferred.",archive_evidence_mode:"historical_metadata_inventory_and_prior_upload_sha256",archive_totals:derivedTotals,register_entries:sources.length,additional_national_entries:additional.length,register_storage_counts:stateCounts,discovery_only_entries:discoveryOnly,supplemental_discovery_entries:newIds.size,supplemental_discovery_sources:supplementalSources,sources,additional_national_sources:additional,additional_or_derived_receipts:supplemental,public_and_research_evidence:{pinned_commit:d.inventory.evidence_commit,tracked_data_json_files:t.repository_data_evidence_files,supplemental_json_files:t.repository_supplemental_data_files,extension_pack_byte_parity:d.extension.app_parity,limit:"Historical pack parity and pinned evidence inventory; not an ordinary-live browser check or new publication."}};
}
function load(root){return Object.fromEntries(Object.entries(paths).map(([k,p])=>[k,JSON.parse(fs.readFileSync(path.join(root,p),'utf8'))]));}
if(require.main===module)process.stdout.write(JSON.stringify(reconcile(load(path.resolve(__dirname,'..'))),null,2)+'\n');
module.exports={reconcile,load};
