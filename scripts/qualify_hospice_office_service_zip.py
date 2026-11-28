"""Offline qualification only: one already-public hospice's historical ZIP evidence.

No network client, input writer, row output, UI or publish action exists here.
The public query URL is not immutable; both external metadata observations
must pin the November edition. An independently approved one-shot runner may
pass one exact response to this module only after satisfying the transport and
catalog admission rules.
"""
from hashlib import sha256
import json
from urllib.parse import urlencode
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DATASET = "95rg-2usp"
CATALOG = "https://data.cms.gov/provider-data/dataset/" + DATASET
DICTIONARY = "https://data.cms.gov/provider-data/sites/default/files/data_dictionaries/hospice/HOSPICE_Data_Dictionary.pdf"
RELEASE = "2026-11-20"
MODIFIED = "2026-11-05"
NATIONAL_ROWS = 278274
DIRECTORY_DATASET = "yc9t-dgbk"
DIRECTORY_COUNT = 6470
DIRECTORY_BYTES = 992670
DIRECTORY_SHA = "3e1cf8b371d40e78ad387a76da5487115c455279087b7672a21bfdc3847b1bb4"
CCN, OFFICE_STATE = "001500", "AZ"
FIELDS = ("cms_certification_number_ccn", "state", "zip_code")
EXPECTED_COUNT = 96
RESPONSE_CAP = 32 * 1024    # One cap/sentinel read; max accepted bytes CAP - 1.
SAMPLE = {"bytes":926,"returned":2,"filtered_count":96,
          "sha256":"bf38127db4f7f9ba349b9bd745d87a59a8ee27b224bc0a9f72b636fd8ea6cbdd"}
CONDITIONS = (
    {"property":FIELDS[0],"value":CCN,"operator":"="},
    {"property":"state","value":OFFICE_STATE,"operator":"="},
)
PARAMS = {"limit":str(EXPECTED_COUNT),"offset":"0"}
for pos, rule in enumerate(CONDITIONS):
    for key,value in rule.items():
        PARAMS[f"conditions[{pos}][{key}]"] = value
REQUEST_URL = f"https://data.cms.gov/provider-data/api/1/datastore/query/{DATASET}/0?" + urlencode(PARAMS)
SCOPE = ("Historical service ZIP observations from the CMS hospice reporting release; the state is the "
         "agency main-office state, not the service ZIP state. No office address, individual, patient count, "
         "current service/availability, legal territory, or full national coverage is inferred.")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def get_pin():
    return {"id":DATASET,"catalog_url":CATALOG,"access_level":"public","release":RELEASE,"modified":MODIFIED,
            "publisher_row_count":NATIONAL_ROWS,"columns":list(FIELDS)}


def admit(metadata):
    """Check normalized catalog receipts; neither input is permission itself."""
    require(type(metadata) is dict and metadata.keys()=={"before","after"},"Need before and after catalog observations")
    for when in ("before","after"):
        x=metadata[when]
        require(type(x) is dict and x==get_pin() and type(x["publisher_row_count"]) is int,
                "Exact public edition/schema/count drift; no fallback to another edition")


def admit_response(status, final_url, encoding=None, declared_length=None):
    """Pure one-shot response check for an independently approved reader."""
    require(type(status) is int and status==200 and final_url==REQUEST_URL,"Source status, URL or redirect refused")
    require(encoding is None or type(encoding) is str and encoding.lower()=="identity","Source encoding refused")
    if declared_length is not None:
        require(type(declared_length) is str and re.fullmatch(r"[0-9]{1,5}",declared_length) is not None
                and 0<int(declared_length)<RESPONSE_CAP,"Source length outside hard bound")


def read_one_body(response, declared_length=None):
    """Make exactly one bounded read from an admitted external stream."""
    raw = response.read(RESPONSE_CAP)
    require(type(raw) is bytes and 0<len(raw)<RESPONSE_CAP and (declared_length is None or len(raw)==int(declared_length)),
            "Truncated, oversized or invalid source body")
    return raw


def object_pairs(items):
    x=dict(items)
    require(len(x)==len(items),"Duplicate JSON key")
    return x


def constant(_):
    raise ValueError("Non-JSON numeric constant")


def json_body(raw):
    return json.loads(raw,object_pairs_hook=object_pairs,parse_constant=constant)


def verify_directory(directory):
    require(type(directory) is bytes and len(directory)==DIRECTORY_BYTES
            and sha256(directory).hexdigest()==DIRECTORY_SHA,"Pinned public hospice directory drift")
    x=json_body(directory)
    require(x["source"]=="hospice" and x["release"]==RELEASE and type(x["row_count"]) is int
            and type(x["records"]) is list and x["row_count"]==len(x["records"])==DIRECTORY_COUNT,
            "Pinned directory metadata drift")
    by_id={}
    for row in x["records"]:
        k=row["ccn"]
        require(type(k) is str and re.fullmatch(r"[0-9A-Z]{6}",k) is not None and k not in by_id,
                "Public directory literal ID malformed or nonunique")
        by_id[k]=row["state"]
    require(by_id.get(CCN)==OFFICE_STATE,"Public directory exact provider/main-office state mismatch")


def verify_query(query):
    # The first tiny probe retained result keys/count only; never reinterpret a
    # materially different echo shape to pass. Stop for an independent review.
    require(type(query) is dict and {"limit","offset","conditions"}<=query.keys(),"Expected exact scope in query echo")
    require(type(query["limit"]) in (int,str) and str(query["limit"])==str(EXPECTED_COUNT)
            and type(query["offset"]) in (int,str) and str(query["offset"])=="0","Query echo pagination drift")
    require(type(query["conditions"]) is list and query["conditions"]==list(CONDITIONS),"Query echo contains other scope")


def qualify(raw, directory, metadata):
    """Qualify a complete in-memory response; return an aggregate receipt only."""
    admit(metadata)
    verify_directory(directory)
    require(type(raw) is bytes and 0<len(raw)<RESPONSE_CAP,"Response bytes outside hard bound")
    x=json_body(raw)
    require(type(x) is dict and x.keys()=={"count","query","results","schema"} and type(x["schema"]) in (dict,list)
            and bool(x["schema"]),"Response envelope drift")
    verify_query(x["query"])
    require(type(x["count"]) is int and x["count"]==EXPECTED_COUNT and type(x["results"]) is list
            and len(x["results"])==EXPECTED_COUNT,"Incomplete or extra response; require exact filtered 96 once")
    zipped=set()
    for row in x["results"]:
        require(type(row) is dict and row.keys()==set(FIELDS) and all(type(token) is str for token in row.values()),
                "Projection must contain only the exact three literal fields")
        require(row[FIELDS[0]]==CCN and row["state"]==OFFICE_STATE,"Wrong literal provider or main-office state")
        token=row["zip_code"]
        require(re.fullmatch(r"[0-9]{5}",token) is not None and token not in zipped,"ZIP shape, duplicate or normalization refused")
        zipped.add(token)
    return {"kind":"hospice_service_zip_offline_complete_scope_only","catalog_id":DATASET,"publisher_release":RELEASE,
            "publisher_modified":MODIFIED,"publisher_national_rows":NATIONAL_ROWS,"source_response_bytes":len(raw),
            "source_response_sha256":sha256(raw).hexdigest(),"public_hospice_directory_sha256":DIRECTORY_SHA,
            "exact_provider_and_main_office_state":True,"publisher_filtered_count":EXPECTED_COUNT,
            "unique_literal_service_zip_count":len(zipped),"retained_provider_rows":0,"retained_zip_values":0,
            "publication_clearance":"pending","scope":SCOPE}


def plan():
    return {"execution":"offline evidence only; no request or publisher rows read by this script",
            "source":get_pin(),"source_dictionary":DICTIONARY,"dictionary_tables":[2,4],
            "scope":{"already_public_provider_ccn":CCN,"main_office_state":OFFICE_STATE,"limits":SCOPE},
            "public_directory":{"dataset":DIRECTORY_DATASET,"sha256":DIRECTORY_SHA,"bytes":DIRECTORY_BYTES,"rows":DIRECTORY_COUNT},
            "past_probe":SAMPLE,"separate_one_shot_requirements":{"request_url":REQUEST_URL,"expected_filtered_count":EXPECTED_COUNT,
                "max_provider_requests":1,"max_read_bytes_including_sentinel":RESPONSE_CAP,
                "max_accepted_body_bytes":RESPONSE_CAP-1,"catalog_admission":"independent exact before and after; stop on drift",
                "retry":False,"redirect":False,"accept_encoding":"identity","raw_writes":False,"publication_approved":False},
            "cap_rationale":("The two-row 926-byte probe does not bound exact serializer/echo overhead at a larger limit; "
                             "allow up to 2 KiB envelope plus 256 bytes per fixed three-short-ASCII-field row "
                             "(26,624 bytes), then enforce one hard 32 KiB read with sentinel. No measured full-response size claimed.")}


if __name__=="__main__":
    print(json.dumps(plan(),sort_keys=True))
