"""Create-only, independently verifiable private source snapshots.

Version key is the exact input SHA, scoped by source and projector version.
Never publish raw data, overwrite national pointers or create public URLs.
"""
import hashlib,json,re
from pathlib import Path
import azure_national_archive as a
from scripts.azure_verified_extension import national_manifest,unchanged,read_small
from scripts.azure_inventory import verify_inventory
from build_combined import require,sha
PREFIX=a.PREFIX+"/source-releases"
KEYS={"hcris-hha-2024","nppes-monthly","nppes-weekly","hha-organizational-ownership","hospice-organizational-ownership","hha-selected-cost-2024","pecos-nppes-identity-candidates","hha-enrollment-organizations","hospice-enrollment-organizations","hcris-hospital-2024-index","hcris-snf-2024-index","hcris-hospice-2014-index","hcris-renal-2011-index","hcris-fqhc-2014-index","hcris-rhc-2017-index","hcris-cmhc-2017-index","ppef-type2-enrollment","epa-sdwa-aggregate","wa-xray-aggregate","il-reportcard-hospitals","il-reportcard-ascs"}
SUPPLEMENTAL_NUMERIC_PARENTS={"hcris-cmhc-2017-numeric":"hcris-cmhc-2017-index","hcris-rhc-2017-numeric":"hcris-rhc-2017-index","hcris-fqhc-2024-numeric":"hcris-fqhc-2014-index","hcris-hospice-2024-numeric":"hcris-hospice-2014-index","hcris-renal-2024-numeric":"hcris-renal-2011-index"}
# Deterministic, nonoverlapping source ordinals for large FY2024 forms.
LARGE_NUMERIC_ROWS={"hospital":19440697,"snf":13769223}
LARGE_NUMERIC_PART_SIZE=3_000_000
LARGE_NUMERIC_SCOPES={}
for form,n in LARGE_NUMERIC_ROWS.items():
    for start in range(1,n+1,LARGE_NUMERIC_PART_SIZE):
        end=min(n,start+LARGE_NUMERIC_PART_SIZE-1)
        key=f"hcris-{form}-2024-numeric-{start:08d}-{end:08d}"
        LARGE_NUMERIC_SCOPES[key]=(form,start,end)
        SUPPLEMENTAL_NUMERIC_PARENTS[key]=f"hcris-{form}-2024-index"
HISTORICAL_NUMERIC_YEARS={"hcris-fqhc-numeric-years-2014-2019":["2014","2015","2016","2017","2018","2019"],"hcris-fqhc-numeric-years-2020-2026":["2020","2021","2022","2023","2025","2026"],"hcris-hospice-numeric-years-2015-2016":["2015","2016"],"hcris-hospice-numeric-years-2017-2018":["2017","2018"],"hcris-hospice-numeric-years-2019-2019":["2019"],"hcris-hospice-numeric-years-2020-2020":["2020"],"hcris-hospice-numeric-years-2021-2021":["2021"],"hcris-hospice-numeric-years-2022-2022":["2022"],"hcris-hospice-numeric-years-2023-2023":["2023"],"hcris-hospice-numeric-years-2025-2026":["2025","2026"],"hcris-renal-numeric-years-2011-2011":["2011"],"hcris-renal-numeric-years-2012-2012":["2012"],"hcris-renal-numeric-years-2013-2013":["2013"],"hcris-renal-numeric-years-2014-2014":["2014"],"hcris-renal-numeric-years-2015-2015":["2015"],"hcris-renal-numeric-years-2016-2016":["2016"],"hcris-renal-numeric-years-2017-2017":["2017"],"hcris-renal-numeric-years-2018-2018":["2018"],"hcris-renal-numeric-years-2019-2019":["2019"],"hcris-renal-numeric-years-2020-2020":["2020"],"hcris-renal-numeric-years-2021-2021":["2021"],"hcris-renal-numeric-years-2022-2022":["2022"],"hcris-renal-numeric-years-2023-2023":["2023"],"hcris-renal-numeric-years-2025-2026":["2025","2026"]}
SUPPLEMENTAL_NUMERIC_PARENTS.update({"hcris-fqhc-numeric-years-2014-2019":"hcris-fqhc-2014-index","hcris-fqhc-numeric-years-2020-2026":"hcris-fqhc-2014-index","hcris-hospice-numeric-years-2015-2016":"hcris-hospice-2014-index","hcris-hospice-numeric-years-2017-2018":"hcris-hospice-2014-index","hcris-hospice-numeric-years-2019-2019":"hcris-hospice-2014-index","hcris-hospice-numeric-years-2020-2020":"hcris-hospice-2014-index","hcris-hospice-numeric-years-2021-2021":"hcris-hospice-2014-index","hcris-hospice-numeric-years-2022-2022":"hcris-hospice-2014-index","hcris-hospice-numeric-years-2023-2023":"hcris-hospice-2014-index","hcris-hospice-numeric-years-2025-2026":"hcris-hospice-2014-index","hcris-renal-numeric-years-2011-2011":"hcris-renal-2011-index","hcris-renal-numeric-years-2012-2012":"hcris-renal-2011-index","hcris-renal-numeric-years-2013-2013":"hcris-renal-2011-index","hcris-renal-numeric-years-2014-2014":"hcris-renal-2011-index","hcris-renal-numeric-years-2015-2015":"hcris-renal-2011-index","hcris-renal-numeric-years-2016-2016":"hcris-renal-2011-index","hcris-renal-numeric-years-2017-2017":"hcris-renal-2011-index","hcris-renal-numeric-years-2018-2018":"hcris-renal-2011-index","hcris-renal-numeric-years-2019-2019":"hcris-renal-2011-index","hcris-renal-numeric-years-2020-2020":"hcris-renal-2011-index","hcris-renal-numeric-years-2021-2021":"hcris-renal-2011-index","hcris-renal-numeric-years-2022-2022":"hcris-renal-2011-index","hcris-renal-numeric-years-2023-2023":"hcris-renal-2011-index","hcris-renal-numeric-years-2025-2026":"hcris-renal-2011-index"})
KEYS.update(SUPPLEMENTAL_NUMERIC_PARENTS)
KEYS.update({"epa-frs-healthcare-aggregate","epa-rcra-healthcare-aggregate","epa-npdes-part1-healthcare-aggregate","osha-enforcement-healthcare-aggregate","mn-boiler-aggregate","mn-elevator-aggregate","il-idph-hospital-directory"})
KEYS.update({"institutional-field-observations","repository-data-evidence","pecos-ppef-enrollment-corroboration"})
KEYS.add("cms-nursing-ownership-organizations")
KEYS.add("irs-eo-bmf-healthcare-organizations")
KEYS.add("hrsa-fixed-health-center-sites")
KEYS.add("irs-990-healthcare-filing-index")
KEYS.add("fema-nri-county-context")
KEYS.add("census-hospital-range-geography-candidates")
KEYS.add("epa-frs-institutional-corroboration")
KEYS.add("usaspending-federal-contract-awards")
KEYS.add("tx-elevator-institutional-candidates")
KEYS.add("hrsa-grants-program-cohorts")
KEYS.add("hrsa-awarded-financial-candidates")
KEYS.update({"epa-rcra-institutional-history","epa-npdes-institutional-history"})
KEYS.update({"mn-boiler-institutional-candidates","mn-elevator-institutional-candidates"})
KEYS.add("epa-portfolio-manager-wui-2019-aggregate")
KEYS.add("usgs-hospital-structure-candidates")
KEYS.add("osha-ita-2025-healthcare-aggregate")
KEYS.add("epa-icis-air-institutional-history")
KEYS.add("nc-con-2026-decisions")
KEYS.add("nc-con-2026-no-review-exemptions")
KEYS.add("fl-elevator-licensure-candidates")
KEYS.add("epa-acres-frs-registry-membership")
KEYS.add("epa-echo-air-emissions-institutional-history")
KEYS.add("nc-dhsr-acute-licensure-institutional")
KEYS.add("nc-smfp-2027-recommended-needs")
KEYS.add("epa-nei-2023-native-healthcare")
KEYS.add("cms-hpt-enforcement-july-2026")
KEYS.add("cms-hpt-cmp-notice-index")
KEYS.add("cms-public-certification-notices")
KEYS.add("cms-qcor-opo-2567")
KEYS.add("cms-qcor-clia-2567")
KEYS.add("cms-qcor-hospice-posted-deficiencies")
KEYS.add("cms-qcor-hospice-enriched-structured")
KEYS.add("cms-qcor-hha-current-structured")
KEYS.add("cms-qcor-hha-current-enriched-structured")
KEYS.add("cms-qcor-icf-structured-fields")
KEYS.add("wa-dshs-nursing-institutional-identity")
KEYS.add("cms-qcor-cah-structured-fields")
KEYS.add("cms-qcor-asc-structured-fields")
KEYS.update({"cms-qcor-transplant-structured-fields","cms-qcor-rhc-structured-fields"})
KEYS.update({"cms-qcor-fqhc-structured-fields","cms-qcor-xray-structured-fields","cms-qcor-prtf-structured-fields","cms-qcor-corf-structured-fields"})
KEYS.add("oig-leie-2026-10-institutional")
KEYS.add("cms-hospital-general-2026-11-12-full-fields")
KEYS.update(["cms-hospital-footnote-crosswalk-2026-11-12","cms-hospital-measure-dates-2026-11-12","cms-hcahps-hospital-2026-11-12","cms-hcahps-state-2026-11-12","cms-hcahps-national-2026-11-12"])
# Explicit November clinical catalog source scopes only.
KEYS.update(["cms-hospital-clinical-complications-hospital-2026-11-12","cms-hospital-clinical-complications-state-2026-11-12","cms-hospital-clinical-complications-national-2026-11-12","cms-hospital-clinical-unplanned-hospital-2026-11-12","cms-hospital-clinical-unplanned-state-2026-11-12","cms-hospital-clinical-unplanned-national-2026-11-12","cms-hospital-clinical-infections-hospital-2026-11-12","cms-hospital-clinical-infections-state-2026-11-12","cms-hospital-clinical-infections-national-2026-11-12","cms-hospital-clinical-timely-hospital-2026-11-12","cms-hospital-clinical-timely-state-2026-11-12","cms-hospital-clinical-timely-national-2026-11-12","cms-hospital-clinical-imaging-hospital-2026-11-12","cms-hospital-clinical-imaging-state-2026-11-12","cms-hospital-clinical-imaging-national-2026-11-12"])
KEYS.update(["cms-oas-hopd-hospital-2026-11-12","cms-oas-hopd-state-2026-11-12","cms-oas-hopd-national-2026-11-12","cms-oas-asc-facility-2026-11-12","cms-oas-asc-state-2026-11-12","cms-oas-asc-national-2026-11-12"])
KEYS.update(["cms-payment-mspb-hospital-2026-11-12","cms-payment-mspb-precision-2026-11-12","cms-payment-mspb-state-2026-11-12","cms-payment-mspb-national-2026-11-12","cms-payment-hrrp-2026-11-12","cms-payment-hac-2026-11-12","cms-payment-vbp-total-2026-11-12","cms-payment-vbp-efficiency-2026-11-12","cms-payment-vbp-clinical-2026-11-12","cms-payment-vbp-safety-2026-11-12","cms-payment-vbp-engagement-2026-11-12","cms-payment-vbp-table1-2026-11-12","cms-payment-vbp-table2-2026-11-12","cms-payment-vbp-table3-2026-11-12","cms-payment-vbp-table4-2026-11-12"])
# Explicit current-edition PCHQR sources, separate from general hospital populations.
KEYS.update(["cms-pch-hcahps-hospital-2026-11-12","cms-pch-hcahps-state-2026-11-12","cms-pch-hcahps-national-2026-11-12","cms-pch-engagement-hospital-2026-11-12","cms-pch-engagement-national-2026-11-12","cms-pch-complications-hospital-2026-11-12","cms-pch-complications-national-2026-11-12","cms-pch-safety-hospital-2026-11-12","cms-pch-palliative-hospital-2026-11-12","cms-pch-palliative-national-2026-11-12"])
KEYS.update(["cms-supplemental-maternal-hospital-2026-11-12","cms-supplemental-patient-reported-hospital-2026-11-12","cms-supplemental-interoperability-hospital-2026-11-12","cms-supplemental-reh-timely-hospital-2026-11-12","cms-supplemental-reh-timely-national-2026-11-12","cms-supplemental-reh-unplanned-hospital-2026-11-12","cms-supplemental-reh-unplanned-national-2026-11-12","cms-supplemental-reh-imaging-hospital-2026-11-12"])
KEYS.update(["cms-catalog-asc-quality-facility-2026-11-12","cms-catalog-asc-quality-state-2026-11-12","cms-catalog-asc-quality-national-2026-11-12","cms-catalog-ipf-facility-2026-11-12","cms-catalog-ipf-state-2026-11-12","cms-catalog-data-updates-2026-11-12"])
KEYS.update(["cms-remaining-vha-behavioral-2026-11-12","cms-remaining-maternal-national-2026-11-12","cms-remaining-maternal-state-2026-11-12","cms-remaining-birthing-map-2026-11-12","cms-remaining-psi-precision-2026-11-12","cms-remaining-spending-claim-2026-11-12","cms-remaining-vha-timely-2026-11-12","cms-remaining-ipf-national-2026-11-12","cms-remaining-cjr-provider-2026-11-12","cms-remaining-vha-provider-2026-11-12","cms-remaining-reh-imaging-national-2026-11-12"])
KEYS.add("epa-sdwis-medical-service-history")
KEYS.add("nyc-distribution-water-history")
KEYS.add("nyc-health-hospitals-procurement")
KEYS.add("cdc-nors-waterborne-reports")
KEYS.add("massdep-selected-pws-index")
MAX_DB=1_500_000_000
def prefix_for(key,digest):
    require(key in KEYS and re.fullmatch(r"[a-f0-9]{64}",digest),"source release identity")
    return PREFIX+"/"+key+"/v1/"+digest
def safe(name,*,directory=False):
    pattern=re.escape(PREFIX)+r"/(?:"+"|".join(sorted(KEYS))+r")/v1/[a-f0-9]{64}"
    pattern+=r"/files" if directory else r"/(?:files/(?:projection.sqlite3|audit.json)|complete.json)"
    require(re.fullmatch(pattern,name),"source archive write/read boundary")
    return name
class SourceAzure(a.Azure):
    def blob(self,n):
        if n.startswith(PREFIX+"/"):safe(n)
        else:a.allowed_name(n)
        return self.container.get_blob_client(n)
    def create(self,n,stream,size,kind):
        safe(n);return super().create(n,stream,size,kind)
    def delete_probe(self,n,etag):
        raise ValueError("no deletion from source archive")
    def list(self,prefix):
        safe(prefix,directory=True)
        for p in self.container.list_blobs(name_starts_with=prefix+"/",include=["metadata"]):
            yield {"name":p.name,"bytes":p.size,"etag":str(p.etag),"folder":str((p.metadata or {}).get("hdi_isfolder","")).lower()=="true"}
def existing(store,key,source_sha):
    prefix=prefix_for(key,source_sha);name=prefix+"/complete.json"
    if not store.exists(name):return None
    rec,_,_=read_small(store,name)
    require(rec["domain"]=="FACILITYSIGNAL_PRIVATE_SOURCE" and rec["status"]=="COMPLETE" and rec["key"]==key and rec["source_sha256"]==source_sha and rec["projector_version"]==1 and rec["payload_prefix"]==prefix+"/files","prior source receipt mismatch")
    files=rec["files"]
    require(len(files)==2 and {x["path"] for x in files}=={"projection.sqlite3","audit.json"},"prior source inventory")
    etags={}
    for r in files:etags[prefix+"/files/"+r["path"]]=a.verify(store,prefix+"/files/"+r["path"],r)
    verify_inventory(store,prefix+"/files",files,etags)
    store.private()
    return rec
def publish(store,key,meta,db,audit,root,national):
    digest=meta["sha256"];prefix=prefix_for(key,digest);payload=prefix+"/files"
    require(0<db.stat().st_size<=MAX_DB,"projection size bound")
    require(not store.exists(prefix+"/complete.json"),"source release already complete")
    require(audit["projection_sha256"]==sha(db) and audit["projection_bytes"]==db.stat().st_size,"local projection pin mismatch")
    audit_path=root/"audit.json";audit_path.write_bytes(a.encode(audit))
    records=[a.rec("projection.sqlite3",db),a.rec("audit.json",audit_path)]
    files={"projection.sqlite3":db,"audit.json":audit_path};etags={}
    unchanged(store,national)
    for r in records:
        name=payload+"/"+r["path"]
        if not store.exists(name):
            with files[r["path"]].open("rb") as f:store.create(name,f,r["bytes"],"application/json" if name.endswith(".json") else "application/octet-stream")
        etags[name]=a.verify(store,name,r)
        require(sha(files[r["path"]])==r["sha256"],"local payload changed")
    inv=verify_inventory(store,payload,records,etags)
    unchanged(store,national)
    receipt={"format_version":1,"domain":"FACILITYSIGNAL_PRIVATE_SOURCE","status":"COMPLETE","key":key,"projector_version":1,"source_sha256":digest,"publisher":meta,"payload_prefix":payload,"base_release":national["pointer"]["release"],"base_receipt_sha256":national["receipt_sha256"],"files":records,"total_bytes":sum(x["bytes"] for x in records),"sha256_readback":True,"inventory":inv,"summary":audit["summary"],"public_promotion":False,"reuse_review":"pending"}
    a.put_bytes(store,prefix+"/complete.json",a.encode(receipt))
    verify_inventory(store,payload,records,etags)
    unchanged(store,national)
    return receipt
