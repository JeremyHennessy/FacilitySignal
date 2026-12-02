"""Exact CMS payment and quality-performance source schemas, November 12, 2026.

Official catalog tables define original column order. Actual CSV headers, current
metastore edition and independent row counts must reconcile before archival.
All program grains remain distinct; these are not civil monetary penalties.
"""
RELEASE="2026-11-12"
IDENTITY=("Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Telephone Number")
VBP_ID=("Fiscal Year",)+IDENTITY[:-1]
VBP_SUFFIX=("Achievement Threshold","Benchmark","Baseline Rate","Performance Rate","Achievement Points","Improvement Points","Measure Score")
PCE_SUFFIX=("Floor","Achievement Threshold","Benchmark","Baseline Rate","Performance Rate","Achievement Points","Improvement Points","Dimension Score")
PCE_PREFIX=("Communication With Nurses","Communication With Doctors","Responsiveness Of Hospital Staff","Care Transition","Communication About Medicines","Cleanliness And Quietness Of Hospital Environment","Discharge Information","Overall Rating Of Hospital")
def blocks(prefixes,suffixes):return tuple(p+" "+s for p in prefixes for s in suffixes)
MEASURE=("Measure ID","Measure Name")
TAIL=("Footnote","Start Date","End Date")
HRRP=("Facility Name","Facility ID","State","Measure Name","Number of Discharges","Footnote","Excess Readmission Ratio","Predicted Readmission Rate","Expected Readmission Rate","Number of Readmissions","Start Date","End Date")
HAC=("Facility Name","Facility ID","State","Fiscal Year","PSI 90 Composite Value","PSI 90 Composite Value Footnote","PSI 90 W Z Score","PSI 90 W Z Footnote","PSI 90 Start Date","PSI 90 End Date")+tuple(p+" "+s for p in ("CLABSI","CAUTI","SSI","CDI","MRSA") for s in ("SIR","SIR Footnote","W Z Score","W Z Footnote"))+("HAI Measures Start Date","HAI Measures End Date","Total HAC Score","Total HAC Score Footnote","Payment Reduction","Payment Reduction Footnote")
TPS=VBP_ID+("Unweighted Normalized Clinical Outcomes Domain Score","Weighted Normalized Clinical Outcomes Domain Score","Unweighted Person And Community Engagement Domain Score","Weighted Person And Community Engagement Domain Score","Unweighted Normalized Safety Domain Score","Weighted Safety Domain Score","Unweighted Normalized Efficiency And Cost Reduction Domain Score","Weighted Efficiency And Cost Reduction Domain Score","Total Performance Score")
def spec(name,ident,fields,count,grain):return ("cms-payment-"+name+"-"+RELEASE,ident,fields,count,grain)
PAYMENT_SPECS={
 "payment-mspb-hospital":spec("mspb-hospital","rrqw-56er",IDENTITY+MEASURE+("Score",)+TAIL,None,"hospital Medicare spending per beneficiary ratio observation"),
 "payment-mspb-precision":spec("mspb-precision","5hk7-b79m",("Facility ID","Measure ID","Value")+TAIL,2974,"hospital CCN-only six-decimal Medicare spending ratio observation"),
 "payment-mspb-state":spec("mspb-state","rs6n-9qwg",("State",)+MEASURE+("Score",)+TAIL,56,"state Medicare spending per beneficiary ratio benchmark"),
 "payment-mspb-national":spec("mspb-national","3n5g-6b7f",MEASURE+("Score","Footnote - Score","National Median","Footnote - National Median","Start Date","End Date"),1,"national spending ratio and national episode-weighted median dollar amount"),
 "payment-hrrp":spec("hrrp","9n3s-kdb3",HRRP,18330,"hospital readmissions reduction program measure observation"),
 "payment-hac":spec("hac","yq43-i98g",HAC,3055,"hospital HAC reduction program fiscal-year row"),
 "payment-vbp-total":spec("vbp-total","ypbt-wvdk",TPS,2455,"hospital value-based purchasing fiscal-year total performance score"),
 "payment-vbp-efficiency":spec("vbp-efficiency","su9h-3pvj",VBP_ID+blocks(("MSPB-1",),VBP_SUFFIX),None,"hospital value-based purchasing fiscal-year efficiency domain measures"),
 "payment-vbp-clinical":spec("vbp-clinical","pudb-wetr",VBP_ID+blocks(("MORT-30-AMI","MORT-30-HF","MORT-30-PN","MORT-30-COPD","MORT-30-CABG","COMP-HIP-KNEE"),VBP_SUFFIX),None,"hospital value-based purchasing fiscal-year clinical outcomes domain measures"),
 "payment-vbp-safety":spec("vbp-safety","dgmq-aat3",VBP_ID+blocks(("HAI-1","HAI-2"),VBP_SUFFIX)+("Combined SSI Measure Score",)+blocks(("HAI-3","HAI-4","HAI-5","HAI-6","SEP-1"),VBP_SUFFIX),None,"hospital value-based purchasing fiscal-year safety domain measures"),
 "payment-vbp-engagement":spec("vbp-engagement","avtz-f2ge",VBP_ID+blocks(PCE_PREFIX,PCE_SUFFIX)+("Hcahps Base Score","Hcahps Consistency Score"),2455,"hospital value-based purchasing fiscal-year person/community engagement domain measures"),
 "payment-vbp-table1":spec("vbp-table1","5gv4-jwyv",("Net Change in Base Operating DRG Payment Amount","Number of Hospitals Receiving this Range"),33,"FY2024 published distribution by net DRG payment change range"),
 "payment-vbp-table2":spec("vbp-table2","xrgf-x36b",("Percentile","Net Change in Base Operating DRG Payment Amount"),13,"FY2024 published percentile distribution of net DRG payment change"),
 "payment-vbp-table3":spec("vbp-table3","u625-zae7",("% Change in Base Operating DRG Payment Amount","Number of Hospitals Receiving this % Change"),23,"FY2024 published distribution by percentage payment change"),
 "payment-vbp-table4":spec("vbp-table4","vtqa-m4zn",("Incentive Payment Range","Number of Hospitals Receiving this Range"),25,"FY2024 published incentive-payment ranges and summary rows")
}
LIMIT="Published CMS Medicare spending and payment-program performance records. Not hospital revenue, invoices, individual patients, property identity, civil monetary penalties, unique adverse events or current compliance. Original source values and fiscal/reporting periods retained. No derived payment amounts or cross-measure risk score. Additional precision MSPB lacks reported state and is not assigned to a directory facility without corroboration. Aggregate ranges/percentiles and summary rows remain unlinked. No public promotion."
def period_pairs(fields):
    return [(f, f[:-len("Start Date")]+"End Date") for f in fields if f.endswith("Start Date") and f[:-len("Start Date")]+"End Date" in fields]
def unit(which,f):
    if "Footnote" in f:return "publisher footnote literal"
    if f.endswith("Date"):return "publisher date literal"
    if f=="Fiscal Year":return "program fiscal year"
    if f=="Payment Reduction":return "publisher payment reduction status; not a civil monetary penalty"
    if f=="National Median":return "US dollars, national episode-weighted median"
    if which.startswith("payment-mspb-") and f in ("Score","Value"):return "published risk-adjusted payment-standardized spending ratio"
    if f=="Excess Readmission Ratio" or f.endswith(" SIR"):return "published ratio"
    if f in ("Predicted Readmission Rate","Expected Readmission Rate"):return "publisher readmission-rate literal; retain native precision"
    if f in ("Number of Discharges","Number of Readmissions"):return "publisher count; not additive across measures"
    if f.endswith(" W Z Score") or f=="Total HAC Score":return "published standardized program score"
    if f.startswith("Number of Hospitals"):return "publisher aggregate count or summary literal; not provider-specific"
    if f.endswith("Points") or f.endswith("Measure Score") or f.endswith("Dimension Score") or f.endswith("Domain Score") or f in ("Total Performance Score","Hcahps Base Score","Hcahps Consistency Score"):return "publisher program points/score; no cross-measure inference"
    if "Payment Amount" in f or f=="Incentive Payment Range":return "publisher currency/percentage range, percentile amount or summary literal"
    return "source-native text; measure-specific semantics retained without inferred unit"
