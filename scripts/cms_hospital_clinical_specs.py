"""Explicit CMS PDC clinical source scopes, November 12, 2026 edition.

Published rows are separate source observations; never sum across clinical,
state, or national grains. Score, estimate and denominator interpretation
requires the measure-specific definition. No public promotion by acquisition.
"""
RELEASE="2026-11-12"
IDENTITY=("Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Telephone Number")
MEASURE=("Measure ID","Measure Name")
TAIL=("Footnote","Start Date","End Date")
COMPARISON=("Number of Hospitals Worse","Number of Hospitals Same","Number of Hospitals Better","Number of Hospitals Too Few")
RETURN=("Number of Hospitals Fewer","Number of Hospitals Average","Number of Hospitals More","Number of Hospitals Too Small")
COMP_H=IDENTITY+MEASURE+("Compared to National","Denominator","Score","Lower Estimate","Higher Estimate")+TAIL
COMP_S=("State",)+MEASURE+COMPARISON+TAIL
COMP_N=MEASURE+("National Rate",)+COMPARISON+TAIL
HAI_H=IDENTITY+MEASURE+("Compared to National","Score")+TAIL
SCORE_S=("State",)+MEASURE+("Score",)+TAIL
SCORE_N=MEASURE+("Score",)+TAIL
def spec(name,ident,fields,rows,grain):
    return ("cms-hospital-clinical-"+name+"-"+RELEASE,ident,fields,rows,grain)
CLINICAL_SPECS={
    "complications-hospital":spec("complications-hospital","ynj2-r877",COMP_H,95740,"hospital complications and mortality measure observation"),
    "complications-state":spec("complications-state","bs2r-24vh",COMP_S,1120,"publisher state comparison count by measure"),
    "complications-national":spec("complications-national","qqw3-t4ie",COMP_N,20,"publisher national rate and comparison counts by measure"),
    "unplanned-hospital":spec("unplanned-hospital","632h-zaca",IDENTITY+MEASURE+("Compared to National","Denominator","Score","Lower Estimate","Higher Estimate","Number of Patients","Number of Patients Returned")+TAIL,67018,"hospital unplanned visit/readmission/return-days measure observation"),
    "unplanned-state":spec("unplanned-state","4gkm-5ypv",COMP_S+RETURN,784,"publisher state comparison and return-days count by measure"),
    "unplanned-national":spec("unplanned-national","cvcs-xecj",COMP_N+RETURN,14,"publisher national rate, comparison and return-days counts by measure"),
    "infections-hospital":spec("infections-hospital","77hc-ibv8",HAI_H,172332,"hospital healthcare-associated infection measure observation"),
    "infections-state":spec("infections-state","k2ze-bqvw",SCORE_S,1008,"publisher state healthcare-associated infection measure"),
    "infections-national":spec("infections-national","yd3s-jyhd",SCORE_N,6,"publisher national healthcare-associated infection measure"),
    "timely-hospital":spec("timely-hospital","yv7e-xc69",IDENTITY+("Condition",)+MEASURE+("Score","Sample")+TAIL,161313,"hospital timely and effective care measure observation"),
    "timely-state":spec("timely-state","apyc-v239",("State","Condition")+MEASURE+("Score",)+TAIL,2408,"publisher state timely and effective care measure"),
    "timely-national":spec("timely-national","isrn-hqyy",MEASURE+("Condition","Category","Score")+TAIL,57,"publisher national timely and effective care measure"),
    "imaging-hospital":spec("imaging-hospital","wkfw-kthe",IDENTITY+MEASURE+("Score",)+TAIL,9246,"hospital outpatient imaging efficiency measure observation"),
    "imaging-state":spec("imaging-state","if5v-4x48",SCORE_S,None,"publisher state outpatient imaging efficiency measure"),
    "imaging-national":spec("imaging-national","di9i-zzrc",SCORE_N,2,"publisher national outpatient imaging efficiency measure"),
}
LIMIT="Publisher aggregate hospital clinical measure observations and distinct state/national benchmark grains. Not individual patient records, unique events, clinical risk scores, current compliance, property identity, or causal findings. Preserve exact source literals, missingness, dates, estimates and denominators. Interpret score/rate/estimate units only against the measure-specific publisher definition. Provider associations are exact reported CCN/state candidates only; unmatched observations remain. No public promotion."
