"""PPS-exempt cancer hospital quality-reporting (PCHQR) source contracts.

CMS Hospitals catalog, November 12, 2026 edition. Headers are based on the
publisher's dataset tables and October 2026 dictionary text. Some indexed
tables have older editions; the actual current CSV and independently reported
API population must match before any archive is admitted.
"""
RELEASE="2026-11-12"
IDENTITY=("Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Telephone Number")
PCH_ID=("Facility ID","Facility Name","Hospital Type","Address","City/Town","State","ZIP Code","County/Parish")
SURVEY=("HCAHPS Measure ID","HCAHPS Question","HCAHPS Answer Description")
SURVEY_HOSPITAL=IDENTITY+SURVEY+("Patient Survey Star Rating","Patient Survey Star Rating Footnote","HCAHPS Answer Percent","HCAHPS Answer Percent Footnote","HCAHPS Linear Mean Value","Number of Completed Surveys","Number of Completed Surveys Footnote","Survey Response Rate Percent","Survey Response Rate Percent Footnote","Start Date","End Date")
PERIOD=("Start Date","End Date")
SURVEY_NATIONAL=("Measure ID","HCAHPS Question","HCAHPS Answer Description","HCAHPS Answer Percent")+PERIOD
MEASURE=("Measure ID","Measure Description")
CARE_HOSPITAL=PCH_ID+MEASURE+("Total Cases","Rate","Footnote")+PERIOD
CARE_NATIONAL=MEASURE+("National Rate",)+PERIOD
COMPLICATIONS_HOSPITAL=PCH_ID+MEASURE+("Total Cases","Performance Category","Rate","Interval Lower Limit","Interval Upper Limit","Footnote")+PERIOD
COMPLICATIONS_NATIONAL=MEASURE+("National Rate","Better","No Different","Worse","Too Small")+PERIOD
SAFETY_HOSPITAL=PCH_ID+("Measure ID","Measure Name","Score","Footnote")+PERIOD
def spec(name,ident,fields,count,grain):
    return ("cms-"+name+"-"+RELEASE,ident,fields,count,grain)
PCH_SPECS={
    "pch-hcahps-hospital":spec("pch-hcahps-hospital","iy27-wz37",SURVEY_HOSPITAL,None,"PCHQR hospital aggregate survey measure/response-category observation"),
    "pch-hcahps-state":spec("pch-hcahps-state","qatj-nmws",("State",)+SURVEY_NATIONAL,None,"PCHQR state aggregate survey measure/response-category observation"),
    "pch-hcahps-national":spec("pch-hcahps-national","9g7e-btyt",SURVEY_NATIONAL,84,"PCHQR national aggregate survey measure/response-category observation"),
    "pch-engagement-hospital":spec("pch-engagement-hospital","1su6-zfft",CARE_HOSPITAL,None,"PCHQR hospital patient-engagement measure observation"),
    "pch-engagement-national":spec("pch-engagement-national","4dyz-5kt1",CARE_NATIONAL,None,"PCHQR national patient-engagement benchmark"),
    "pch-complications-hospital":spec("pch-complications-hospital","z8ax-x9j1",COMPLICATIONS_HOSPITAL,None,"PCHQR hospital complications and unplanned visits measure observation"),
    "pch-complications-national":spec("pch-complications-national","jfnd-nl7s",COMPLICATIONS_NATIONAL,None,"PCHQR national complications and unplanned visits benchmark"),
    "pch-safety-hospital":spec("pch-safety-hospital","k653-4ka8",SAFETY_HOSPITAL,None,"PCHQR hospital healthcare-associated infection measure observation"),
    "pch-palliative-hospital":spec("pch-palliative-hospital","qoeg-w7ck",CARE_HOSPITAL,44,"PCHQR hospital palliative-care measure observation"),
    "pch-palliative-national":spec("pch-palliative-national","qigt-w5cx",CARE_NATIONAL,4,"PCHQR national palliative-care benchmark"),
}
LIMIT="PCHQR aggregate publisher-reported hospital measures and distinct state/national benchmarks. Not individual patient records, reviews, current compliance, unique patient counts, property identity or independently established clinical risk. Measure-specific score and rate units, original periods and missingness must remain distinct. Do not sum repeated denominators or survey counts. No public promotion."
def unit(field,default):
    if field in ("Score","Rate","National Rate","Interval Lower Limit","Interval Upper Limit"):
        return "measure-specific publisher literal; verify measure definition before comparison"
    if field in ("Total Cases","Better","No Different","Worse","Too Small"):
        return "publisher-reported count literal; not additive across measures"
    return default
