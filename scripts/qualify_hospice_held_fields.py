"""Bounded exact-edition diagnostics of held hospice identifier/type and generic fields.

No source values, identifiers, raw descriptions, hashes of individual rows,
names, narratives, Azure writes or public records leave this diagnostic.
"""
import argparse
from collections import Counter
import hashlib,json,re,tempfile
from pathlib import Path
import openpyxl
from build_combined import require
from scripts import archive_qcor_hospice as archive
from scripts import qualify_qcor_hospice_workbook as source

ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"research/qcor_hospice_archive_receipt_20261203.json"
SURVEY_CANDIDATES=archive.SURVEY_TYPES | {"initial follow up","initial with ccn follow up",
        "follow up","complaint follow-up","complaint follow up","other fed","sample validation survey",
        "full accreditation survey","initial accreditation","focused infection control survey"}
CFR=re.compile(r"[0-9]{1,3}(?:\.[0-9]{1,4})?(?:\([A-Za-z0-9]{1,5}\))*\Z")
CFR_TEXT=re.compile(r"(?:42\s+CFR\s+)?[0-9]{1,3}\.[0-9]{1,4}(?:\([A-Za-z0-9]{1,5}\))*(?:\s*[,;]\s*(?:42\s+CFR\s+)?[0-9]{1,3}\.[0-9]{1,4}(?:\([A-Za-z0-9]{1,5}\))*)*\Z",re.I)

def pinned():
    p=json.loads(PIN.read_text());x,y=p["archive"],p["independent_readback"]
    require(p["workflow_run"]==47174096121 and p["archive_job"]==144495399171 and p["readback_job"]==144496094506
            and p["independent_artifact_byte_rehash"] is True and p["independent_receipt_parity"] is True
            and x["status"]==y["status"]=="PASS" and x["receipt"]==y["receipt"]
            and y["publisher_downloads"]==0 and y["independent_sqlite_reconciliation"] is True
            and x["receipt"]["publisher"]["projected_rows_sha256"]=="b9e35f080e91ea7c68abc4ab5e71457bf662b8132622cc0c05d8e55c4300c7ec"
            and x["receipt"]["summary"]["stored_rows"]==89041,"exact private archive proof")
    return x["receipt"]

def mask(v):
    if v is None or v=="":return "blank"
    if not isinstance(v,str):return "nontext"
    if len(v)>32:return "over_32"
    return "".join("9" if "0"<=c<="9" else "A" if "A"<=c<="Z" or "a"<=c<="z" else
                   "-" if c=="-" else "S" if c.isspace() else "P" for c in v)

def ccn_shape(v):
    if not isinstance(v,str):return mask(v)
    if re.fullmatch(r"[0-9]{2}[A-Za-z][0-9]{3}",v):return "two_digits_letter_three_digits"
    if re.fullmatch(r"[A-Da-d][0-9]{5}",v) or re.fullmatch(r"[Ee][123][0-9]{4}",v):
        return "documented_additional_prefix_shape"
    if re.fullmatch(r"[A-Za-z0-9]{6}",v):return "other_six_alphanumeric"
    return mask(v)

def survey_type(v):
    if not isinstance(v,str):return "nontext"
    normalized=" ".join(v.casefold().replace("-"," ").split())
    matches={s for s in SURVEY_CANDIDATES if " ".join(s.replace("-"," ").split())==normalized}
    if matches:return sorted(matches)[0]
    return "unknown_literal"

def generic_shape(v):
    if v is None or v=="":return "blank"
    if not isinstance(v,str):return "nontext"
    if len(v)>300:return "over_300"
    if any(ord(c)<32 for c in v):return "control_or_multiline"
    return "bounded_single_line_text"

def cfr_shape(v):
    if v is None or v=="":return "blank"
    if type(v) in (int,float):return "numeric_cell"
    if not isinstance(v,str):return "other_type"
    if len(v)<=120 and CFR_TEXT.fullmatch(v.strip()):return "bounded_cfr_text_shape"
    if len(v)<=120 and CFR.fullmatch(v.strip()):return "bounded_cfr_token_shape"
    return "unqualified_text_shape"

def profile(path,q,pin):
    source.safe_zip(path,"xl/workbook.xml",2_000_000_000)
    b=openpyxl.load_workbook(path,read_only=True,data_only=True,keep_links=False)
    try:
        require(len(b.worksheets)==1,"worksheet")
        sheet=b.worksheets[0];sheet.reset_dimensions();it=iter(sheet.iter_rows(values_only=True))
        header=tuple(next(it,()))
        require(len(header)==29 and hashlib.sha256(archive.encode(header)).hexdigest()==q["worksheets"][0]["header_sha256"],"exact header pin")
        rows=[];ccn_masks=Counter();event_masks=Counter();survey_domains=Counter();generic=Counter();cfr=Counter()
        description_digests=set();tag_description_pairs=set();desc_max=0
        for ordinal,row in enumerate(it,2):
            require(ordinal<=89042 and len(row)<=29,"row bound")
            row=tuple(row)+(None,)*(29-len(row))
            projected=archive.project_row(ordinal,row);rows.append(projected)
            d=dict(zip(archive.COLS,projected))
            if d["reported_ccn_status"]=="unqualified_literal":ccn_masks[ccn_shape(row[0])]+=1
            if d["survey_event_status"]=="unqualified_literal":event_masks[mask(row[11])]+=1
            if d["survey_type_status"]=="unqualified_literal":survey_domains[survey_type(row[9])]+=1
            g=generic_shape(row[14]);generic[g]+=1;cfr[cfr_shape(row[15])]+=1
            if g=="bounded_single_line_text":
                desc_max=max(desc_max,len(row[14]))
                digest=hashlib.sha256(row[14].encode()).digest();description_digests.add(digest)
                if d["deficiency_tag_status"]=="qualified":tag_description_pairs.add((d["deficiency_tag"],digest))
        summary=archive.summarize(rows,89041)
        require(summary==pin["summary"] and archive.rows_digest(rows)==pin["publisher"]["projected_rows_sha256"],"exact prior archive parity")
        fs=summary["field_states"]
        require(sum(ccn_masks.values())==fs["reported_ccn"]["unqualified_literal"]
            and sum(event_masks.values())==fs["survey_event"]["unqualified_literal"]
            and sum(survey_domains.values())==fs["survey_type"]["unqualified_literal"]
            and sum(generic.values())==sum(cfr.values())==89041,"held-domain population parity")
        require(len(ccn_masks)<=1000 and len(event_masks)<=1000,"bounded aggregate mask inventory")
        return {"status":"HELD_FIELD_DOMAINS_PROFILED","source_rows":89041,"source_sha256":archive.DIGEST,
                "prior_projection_sha256":summary["projected_rows_sha256"],
                "unqualified_ccn_shape_counts":dict(ccn_masks),"unqualified_event_shape_counts":dict(event_masks),
                "unqualified_survey_type_candidate_counts":dict(survey_domains),
                "generic_description_shape_counts":dict(generic),"generic_description_distinct_bounded_count":len(description_digests),
                "generic_description_bounded_max_length":desc_max,"tag_description_pair_cardinality":len(tag_description_pairs),
                "cited_regulation_shape_counts":dict(cfr),"retained_row_level_records":0,
                "retained_narratives":0,"confirmed_facility_associations":0,"azure_writes":0,"public_promotion":False,
                "scope":"Aggregate lexical shapes and closed dictionary category candidates only; no identity equivalence, newly qualified literals or public reuse approval."}
    finally:b.close()

def main():
    p=argparse.ArgumentParser();p.add_argument("--audit",type=Path,required=True);args=p.parse_args()
    require(not args.audit.exists() and not args.audit.resolve().is_relative_to(ROOT),"fresh external audit")
    stage="publisher_transport"
    try:
        q=archive.proof();pin=pinned()
        with tempfile.TemporaryDirectory(prefix="hospice-held-") as tmp:
            path=Path(tmp)/"source.xlsx"
            meta=source.download(source.WORKBOOK,path,"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            require(meta["sha256"]==archive.DIGEST and meta["bytes"]==q["workbook"]["bytes"],"exact edition")
            stage="held_field_profile";result=profile(path,q,pin)
        result.update(publisher=meta,publisher_workbook_downloads=1)
        with args.audit.open("x",encoding="utf-8") as f:json.dump(result,f,sort_keys=True,indent=2);f.write("\n")
        print("FACILITYSIGNAL_HOSPICE_HELD_FIELDS",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,"Hospice held-field diagnostic stopped at "+stage+"; no source values emitted.\n")

if __name__=="__main__":main()
