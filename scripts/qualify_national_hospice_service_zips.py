"""Aggregate-only, offline qualifier for one historically pinned CMS hospice ZIP file.

No request/client/output file implementation is present. Any independently
approved runner must verify the catalog/count/header observations around its
single transfer, provide one in-memory CSV response, then dispose of it.
"""
from collections import Counter
import csv
from dataclasses import dataclass
from hashlib import sha256
import io
import json
import re

CATALOG = "https://data.cms.gov/provider-data/dataset/95rg-2usp"
CATALOG_API = "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/95rg-2usp"
COUNT_API = "https://data.cms.gov/provider-data/api/1/datastore/query/95rg-2usp/0?limit=1&offset=0"
SOURCE = "https://data.cms.gov/provider-data/sites/default/files/resources/1ac36db3a1375d7c946d2f5ccd6783f1_1793909116/Hospice_Zip_Nov2026.csv"
DICTIONARY = "https://data.cms.gov/provider-data/sites/default/files/data_dictionaries/hospice/HOSPICE_Data_Dictionary.pdf"
REUSE = "https://data.cms.gov/provider-data/topics/hospice-care/technical-details"
RELEASE, MODIFIED = "2026-11-20", "2026-11-05"
LAST_MODIFIED = "Thu, 05 Nov 2026 20:05:39 GMT"
NATIONAL_ROWS, SIZE, DIRECTORY_ROWS = 278274, 4730705, 6470
HEADERS = ("State", "CMS Certification Number (CCN)", "ZIP Code")
DIRECTORY_SHA = "3e1cf8b371d40e78ad387a76da5487115c455279087b7672a21bfdc3847b1bb4"
PROOF_SHA = "72700d6180c7e8ce22f8b49212e6ad0074f166d41d9880d0749cb3a2520c528e"
PROBE_RESPONSE_SHA = "4aee52672006f1f11e785ac82548af35f82884572290f22be84388cac2aba069"
CATALOG_SHA = "d9bb2d1181ad78a871d110e0b6c29e170073039e000ff85f0c4f940ae87eb176"
TARGET, TARGET_STATE, TARGET_ZIPS = "001500", "AZ", 96
META_CAP, MAX_BODY = 32*1024, 5*1024*1024
CCN, ZIP5, SHA = re.compile(r"[0-9A-Z]{6}"), re.compile(r"[0-9]{5}"), re.compile(r"[0-9a-f]{64}")
STATES = frozenset("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY AS GU MP PR VI".split())
SCOPE = ("Historic CMS-reported service ZIP observations, not patients/counts, active coverage, service-area "
         "state, a provider office address, certified operating area, a site or national coverage for an unmatched provider.")


@dataclass(frozen=True)
class Pins:
    size: int = SIZE
    rows: int = NATIONAL_ROWS
    directory_rows: int = DIRECTORY_ROWS
    directory_size: int = 992670
    directory_sha: str = DIRECTORY_SHA
    proof_sha: str = PROOF_SHA


EXACT = Pins()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique_pairs(items):
    result = dict(items)
    require(len(result)==len(items),"Duplicate JSON key")
    return result


def edition(p=EXACT):
    # The prior public header response did not publish a checksum. A reviewed
    # runner may supply one only if separately authenticated as publisher-owned.
    return {"id":"95rg-2usp","access_level":"public","release":RELEASE,"modified":MODIFIED,
            "catalog_response_sha256":CATALOG_SHA,"url":SOURCE,"rows":p.rows,"columns":list(HEADERS),
            "wire_content_type":"text/csv","wire_content_length":p.size,"wire_last_modified":LAST_MODIFIED,
            "publisher_sha256":None}


def admit(meta, p=EXACT):
    require(type(meta) is dict and meta.keys()=={"before","after"},"Exact before/after observations required")
    a,b=meta["before"],meta["after"]
    require(type(a) is dict and type(b) is dict and a==b and a.keys()==edition(p).keys(),"Edition or metadata drift")
    expected=edition(p)
    publisher_digest=a["publisher_sha256"]
    require(publisher_digest is None or (type(publisher_digest) is str and SHA.fullmatch(publisher_digest) is not None),
            "Unqualified publisher digest syntax")
    require(type(a["wire_content_length"]) is int and type(a["rows"]) is int
            and a=={**expected,"publisher_sha256":publisher_digest},"Catalog/path/size/edition drift")
    return publisher_digest


def admit_wire(status, final_url, encoding, length, media_type, last_modified, p=EXACT):
    require(type(status) is int and status==200 and final_url==SOURCE,"Source status, URL or redirect refused")
    require(encoding is None or (type(encoding) is str and encoding.lower()=="identity"),"Source encoding refused")
    require(length==str(p.size) and media_type=="text/csv" and last_modified==LAST_MODIFIED,"Source wire headers drifted")
    require(0<p.size<MAX_BODY,"Exact source cannot fit transfer bound")


def read_one_body(response, p=EXACT):
    require(0<p.size<MAX_BODY,"Read cannot fit exact transfer bound")
    raw=response.read(p.size+1)
    require(type(raw) is bytes and len(raw)==p.size,"Truncated/oversized source body or length changed")
    return raw


def directory_rows(raw, p):
    require(type(raw) is bytes and len(raw)==p.directory_size and sha256(raw).hexdigest()==p.directory_sha,
            "Exact approved hospice directory pin drift")
    x=json.loads(raw,object_pairs_hook=unique_pairs)
    require(type(x["records"]) is list and type(x["row_count"]) is int and x["source"]=="hospice"
            and x["release"]==RELEASE and x["row_count"]==len(x["records"])==p.directory_rows,"Directory envelope drift")
    ids={}
    for item in x["records"]:
        ident,state=item["ccn"],item["state"]
        require(type(ident) is str and type(state) is str and CCN.fullmatch(ident) is not None
                and state in STATES and ident not in ids,"Malformed or nonunique directory identity")
        ids[ident]=state
    require(ids.get(TARGET)==TARGET_STATE,"Independent sample not in exact directory scope")
    return ids


def prior_sample_proof(raw, p):
    require(type(raw) is bytes and 0<len(raw)<META_CAP and sha256(raw).hexdigest()==p.proof_sha,
            "Independent exact one-provider receipt missing or changed")
    # The exact independently retained writer appended two literal bytes
    # backslash+n. Parse payload only after pinning original, unmodified bytes.
    trailer=bytes((92,110))
    x=json.loads(raw[:-2] if raw.endswith(trailer) else raw,object_pairs_hook=unique_pairs)
    require(type(x) is dict,"Independent exact provider proof is not an object")
    fields={"kind":"hospice_service_zip_offline_complete_scope_only","catalog_id":"95rg-2usp","publisher_release":RELEASE,
            "publisher_modified":MODIFIED,"publisher_national_rows":NATIONAL_ROWS,"public_hospice_directory_sha256":DIRECTORY_SHA,
            "exact_provider_and_main_office_state":True,"source_response_sha256":PROBE_RESPONSE_SHA,
            "publisher_filtered_count":TARGET_ZIPS,"unique_literal_service_zip_count":TARGET_ZIPS,
            "retained_provider_rows":0,"retained_zip_values":0}
    require(all(x.get(k)==v and type(x.get(k)) is type(v) for k,v in fields.items()),"Independent exact provider proof drift")


def qualify(raw, directory, sample_proof, observations, p=EXACT):
    publisher_digest=admit(observations,p)
    prior_sample_proof(sample_proof,p)
    ids=directory_rows(directory,p)
    require(type(raw) is bytes and len(raw)==p.size and 0<len(raw)<MAX_BODY,"Exact observed publisher byte size changed")
    observed_digest=sha256(raw).hexdigest()
    require(publisher_digest is None or publisher_digest==observed_digest,"Authenticated publisher digest mismatch")
    reader=csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
    require(tuple(next(reader,()))==HEADERS,"Publisher CSV header drift")
    # Identity and ZIP diagnostics are independent views. Row dispositions are
    # disjoint, identity-first; duplicate literal copies include ineligible data.
    positions=Counter()
    identity=Counter()
    zip_state=Counter()
    repeated=0
    source_seen=set()
    provider_seen=set()
    provider_contested=set()
    exact_provider_counts=Counter()
    n=0
    for n,row in enumerate(reader,1):
        require(n<=p.rows,"Publisher row bound exceeded")
        if len(row)!=len(HEADERS):
            positions["malformed_row_width"]+=1
            if len(row)>=2 and row[1] in ids:
                provider_seen.add(row[1]);provider_contested.add(row[1])
            continue
        state,ident,z=row
        if ident in ids:
            provider_seen.add(ident)
        if CCN.fullmatch(ident) is None:
            i="malformed_ccn"
        elif state not in STATES:
            i="malformed_main_office_state"
        elif ident not in ids:
            i="unmatched_ccn"
        elif ids[ident]!=state:
            i="wrong_main_office_state"
        else:
            i="exact_directory_ccn_main_office_state"
        k="blank_zip" if z=="" else "valid_literal_zip5" if ZIP5.fullmatch(z) else "malformed_zip"
        identity[i]+=1
        zip_state[k]+=1
        key=(ident,state,z)
        duplicate=key in source_seen
        if duplicate:
            repeated+=1
        source_seen.add(key)
        if i!="exact_directory_ccn_main_office_state":
            position=i
        elif k!="valid_literal_zip5":
            position=k
        elif duplicate:
            position="duplicate_eligible_literal_triple"
        else:
            position="eligible_unique_literal_triple"
            exact_provider_counts[ident]+=1
        positions[position]+=1
        if ident in ids and position!="eligible_unique_literal_triple":
            provider_contested.add(ident)
    require(n==p.rows==sum(positions.values()),"Publisher count reconciliation failed")
    require(len(source_seen)+repeated==n-positions["malformed_row_width"],"Literal duplicate reconciliation failed")
    require(exact_provider_counts[TARGET]==TARGET_ZIPS and TARGET not in provider_contested,"National CSV does not corroborate exact 96-scope prior proof")
    qualified=set(exact_provider_counts)
    clean=qualified-provider_contested
    require(qualified<=provider_seen<=set(ids) and sum(exact_provider_counts.values())==positions["eligible_unique_literal_triple"],
            "Exact directory match reconciliation failed")
    distinct_positions=("malformed_row_width","malformed_ccn","malformed_main_office_state","unmatched_ccn",
                        "wrong_main_office_state","blank_zip","malformed_zip","duplicate_eligible_literal_triple","eligible_unique_literal_triple")
    return {"kind":"cms_national_hospice_zip_offline_aggregate","publisher_dataset":"95rg-2usp","publisher_release":RELEASE,
            "publisher_modified":MODIFIED,"publisher_distribution":SOURCE,"source_bytes":p.size,"source_rows":n,
            "observed_source_sha256":observed_digest,"publisher_supplied_sha256":publisher_digest,
            "catalog_response_sha256":CATALOG_SHA,"public_hospice_directory_sha256":p.directory_sha,
            "prior_provider_aggregate_sha256":p.proof_sha,"prior_exact_public_fixture_unique_zip_count":TARGET_ZIPS,
            "prior_fixture_reconciliation_level":"literal CCN/main-office state and unique ZIP count only; no prior ZIP set retained",
            "first_observed_digest_only":publisher_digest is None,
            "publication_clearance":"pending_first_observed_source_digest_review" if publisher_digest is None else "pending_independent_release_review",
            "source_duplicate_literal_rows_all_scopes":repeated,
            "source_row_dispositions_identity_first":{k:positions[k] for k in distinct_positions},
            "identity_diagnostics_well_formed_width":{k:identity[k] for k in (*distinct_positions[1:5],"exact_directory_ccn_main_office_state")},
            "zip_shape_diagnostics_well_formed_width":{k:zip_state[k] for k in ("blank_zip","malformed_zip","valid_literal_zip5")},
            "public_directory_records":len(ids),"public_directory_providers_with_eligible_zip":len(qualified),
            "public_directory_clean_matched_providers":len(clean),"public_directory_clean_provider_unique_zip_rows":sum(exact_provider_counts[k] for k in clean),
            "public_directory_with_match_but_contested":len(qualified-clean),
            "public_directory_seen_but_without_eligible_zip":len(provider_seen-qualified),
            "public_directory_never_seen":len(ids)-len(provider_seen),
            "retained_provider_rows":0,"retained_zip_values":0,"scope":SCOPE}


def plan():
    return {"execution":"offline only; no HTTP or publisher rows read by default","source":edition(),
            "before_and_after_catalog":CATALOG_API,"before_and_after_national_count":COUNT_API,"dictionary":DICTIONARY,
            "publisher_reuse_guidance":REUSE,"public_directory_sha256":DIRECTORY_SHA,"prior_receipt_sha256":PROOF_SHA,
            "network_if_separately_approved":{"csv_request_limit":1,"raw_csv_read_including_sentinel":SIZE+1,
                "max_metadata_http_responses":6,"max_metadata_bytes_each":META_CAP,
                "max_response_body_bytes_all":SIZE+1+6*META_CAP,"timeout_seconds":25,"no_retry_or_redirect":True,
                "no_provider_query":True,"no_raw_retention":True,"read_only":True},
            "limits":SCOPE,"publication_approved":False}


if __name__=="__main__":
    print(json.dumps(plan(),sort_keys=True))
