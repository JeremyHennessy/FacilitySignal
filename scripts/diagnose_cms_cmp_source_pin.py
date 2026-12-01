"""One bounded read-only CMP source-pin diagnostic; no Azure credentials or writes."""
import argparse
import hashlib
import json
from urllib.error import HTTPError, URLError
from scripts import archive_cms_cmp_notice_index as archive

SAFE = {"official index response":"response_identity_or_media",
        "index byte bound":"response_byte_bound"}

def inspect(raw):
    result = {"status":"PROBE_ONLY","source_sha256":hashlib.sha256(raw).hexdigest(),
              "source_bytes":len(raw),"prior_digest_matches":hashlib.sha256(raw).hexdigest()==archive.PRIOR_DIGEST,
              "prior_edition_marker_present":archive.PAGE_EDITION.encode() in raw,
              "publisher_downloads":1,"pdfs_retrieved":0,"retained_rows":0,"azure_writes":0,
              "public_promotion":False}
    try:
        structural=archive.structural.qualify(raw)
        result["structural_summary"]={k:structural[k] for k in (
            "notice_index_rows","action_date_mentions","multi_action_date_rows","under_review_marker_rows",
            "action_date_mentions_by_year","effective_date_rows_by_year")}
        rows=archive.parse(raw)
        result["reference_contract_pass"]=True
        result["native_rows_sha256"]=hashlib.sha256(archive.a.encode(rows)).hexdigest()
    except Exception:
        result["reference_contract_pass"]=False
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--actual",action="store_true",required=True)
    p.parse_args()
    try:
        result=inspect(archive.retrieve_page())
    except HTTPError as e:
        result={"status":"PUBLISHER_HTTP_STOP","http_status":e.code,"public_promotion":False,"azure_writes":0}
    except URLError:
        result={"status":"PUBLISHER_TRANSPORT_STOP","public_promotion":False,"azure_writes":0}
    except ValueError as e:
        result={"status":"PUBLISHER_RESPONSE_STOP","reason":SAFE.get(str(e),"unknown_guard"),
                "public_promotion":False,"azure_writes":0}
    except Exception:
        result={"status":"PUBLISHER_UNCLASSIFIED_STOP","public_promotion":False,"azure_writes":0}
    print("FACILITYSIGNAL_CMP_PIN_DIAGNOSTIC",json.dumps(result,sort_keys=True),flush=True)
    if result["status"]!="PROBE_ONLY":
        raise SystemExit(1)

if __name__=="__main__":main()
