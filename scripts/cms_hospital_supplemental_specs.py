"""Exact November 12, 2026 CMS catalog schemas; private acquisition candidates.
Rows and header order must be independently confirmed by the existing archive
pipeline. These are published aggregate provider/benchmark observations.
"""
RELEASE = "2026-11-12"
IDENTITY = ("Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Telephone Number")
MEASURE = ("Measure ID","Measure Name")
TAIL = ("Footnote","Start Date","End Date")
def spec(name, ident, fields, count, grain):
    return ("cms-supplemental-"+name+"-"+RELEASE,ident,fields,count,grain)
SUPPLEMENTAL_SPECS = {
    "supplemental-maternal-hospital": spec("maternal-hospital","nrdb-3fcy",IDENTITY+MEASURE+("Category","Score","Sample")+TAIL,17945,"hospital maternal health measure and reporting period"),
    "supplemental-patient-reported-hospital": spec("patient-reported-hospital","mxtu-43qs",IDENTITY+MEASURE+("Voluntary_Reporting","Score")+TAIL,4623,"hospital aggregate patient-reported outcome performance measure and reporting period"),
    "supplemental-interoperability-hospital": spec("interoperability-hospital","f4ga-b9gx",IDENTITY+("CEHRT ID","Meets criteria for promoting interoperability of EHRs","Start Date","End Date"),4623,"hospital reported interoperability criteria and CEHRT identifier for reporting period"),
    "supplemental-reh-timely-hospital": spec("reh-timely-hospital","97xg-v3wv",IDENTITY+("Condition",)+MEASURE+("Score","Sample")+TAIL,196,"rural emergency hospital timely care measure and reporting period"),
    "supplemental-reh-timely-national": spec("reh-timely-national","d2k3-k3ac",MEASURE+("Condition","Category","Score")+TAIL,8,"national rural emergency hospital timely care benchmark"),
    "supplemental-reh-unplanned-hospital": spec("reh-unplanned-hospital","zez1-ka2w",IDENTITY+MEASURE+("Compared to National","Denominator","Score","Lower Estimate","Higher Estimate")+TAIL,49,"rural emergency hospital unplanned visit measure and reporting period"),
    "supplemental-reh-unplanned-national": spec("reh-unplanned-national","uk3n-au7a",MEASURE+("National Rate","Number of Hospitals Worse","Number of Hospitals Same","Number of Hospitals Better","Number of Hospitals Too Few")+TAIL,1,"national rural emergency hospital unplanned visit benchmark"),
    "supplemental-reh-imaging-hospital": spec("reh-imaging-hospital","7peb-i4pi",IDENTITY+MEASURE+("Score",)+TAIL,49,"rural emergency hospital outpatient imaging measure and reporting period"),
}
LIMIT = ("Published hospital-level or national aggregate measures; not individual patient records, patient reviews, current regulatory compliance, physical property identity, equipment inventories, or cross-program performance comparisons. "
         "Provider associations are exact CCN/state candidates only; unmatched rows and missingness retained. "
         "CEHRT identifier is publisher reported technology certification context, not proof of installed or currently used equipment. National rows are never provider-linked. No public promotion.")
def unit(which, field):
    if field == "Telephone Number": return "presence only"
    if field.endswith("Date"): return "publisher date literal"
    if field == "CEHRT ID": return "source-native reported certification identifier"
    if field in ("Meets criteria for promoting interoperability of EHRs","Voluntary_Reporting","Compared to National","Category"):
        return "publisher-reported categorical literal"
    if field in ("Sample","Denominator") or field.startswith("Number of Hospitals"):
        return "publisher count literal; not additive across measures"
    if field in ("Score","National Rate","Lower Estimate","Higher Estimate"):
        return "measure-specific literal; retain original precision and unit pending exact measure dictionary qualification"
    if field == "Footnote": return "publisher footnote literal"
    return "source-native text"
