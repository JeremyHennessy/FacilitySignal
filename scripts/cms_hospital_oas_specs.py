"""Exact November 12, 2026 CMS OAS CAHPS current-edition source contracts.

Source schemas observed in official CMS dataset tables; runtime acquisition must
match the publisher's exact CSV header, edition and independent row count.
Hospital outpatient and ASC populations and state/national grains stay separate.
"""
RELEASE="2026-11-12"
IDENTITY=("Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Telephone Number")
SURVEY=("OAS CAHPS Measure ID","OAS CAHPS Question","OAS CAHPS Answer Description")
OUTPATIENT=IDENTITY+SURVEY+("OAS CAHPS Answer Percent","OAS CAHPS Answer Percent Footnote","OAS CAHPS Linear Mean Value","Number of Completed Surveys","Number of Completed Surveys Footnote","Survey Response Rate Percent","Survey Response Rate Percent Footnote","Start Date","End Date")
NATIONAL=SURVEY+("OAS CAHPS Answer Percent","OAS CAHPS Answer Percent Footnote","Start Date","End Date")
def spec(name,ident,fields,count,grain):
    return ("cms-oas-"+name+"-"+RELEASE,ident,fields,count,grain)
OAS_SPECS={
    "oas-hopd-hospital":spec("hopd-hospital","yizn-abxn",OUTPATIENT,92460,"hospital outpatient department aggregate survey measure/response observation"),
    "oas-hopd-state":spec("hopd-state","6pfg-whmx",("State",)+NATIONAL,840,"hospital outpatient department state benchmark"),
    "oas-hopd-national":spec("hopd-national","s5pj-hua3",NATIONAL,None,"hospital outpatient department national benchmark"),
    "oas-asc-facility":spec("asc-facility","48nr-hqxx",OUTPATIENT,169700,"ambulatory surgical center aggregate survey measure/response observation"),
    "oas-asc-state":spec("asc-state","x663-bwbj",("State",)+NATIONAL,840,"ambulatory surgical center state benchmark"),
    "oas-asc-national":spec("asc-national","tf3h-mrrs",NATIONAL,15,"ambulatory surgical center national benchmark"),
}
LIMIT="Publisher aggregate outpatient surgery patient-experience observations. Hospital outpatient departments and ambulatory surgical centers have distinct identifiers and populations. State and national benchmark grains are not hospital or ASC rows. No individual patient reviews or survey respondents, summed repeated survey counts, clinical risk, current compliance or property inference. ASC facility identifiers remain source-native without a qualified ASC directory link; hospital associations require exact CCN/state. Preserve source literals and dates. No public promotion."
