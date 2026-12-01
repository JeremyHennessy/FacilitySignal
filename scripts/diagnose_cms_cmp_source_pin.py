"""One bounded read-only CMP source-pin diagnostic; no Azure credentials or writes."""
import argparse
import hashlib
import json
import re
from collections import Counter
from urllib.parse import urlsplit, urljoin
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPRedirectHandler
from scripts import archive_cms_cmp_notice_index as archive

SAFE = {"official index response":"response_identity_or_media",
        "index byte bound":"response_byte_bound"}

REFERENCE_REASONS = {"nested notice anchor":"nested_anchor",
    "unclosed anchor":"unclosed_anchor","one native index table":"table_scope",
    "prior index grain":"index_grain","unexpected notice link position":"link_position",
    "notice anchor date":"anchor_date","notice URL":"reference_url_shape",
    "qualified official PDF reference":"reference_url_domain",
    "institutional index name":"institutional_name_domain",
    "one official document reference per action date":"reference_date_parity",
    "notice link scope":"reference_scope","document reference uniqueness":"reference_uniqueness"}

def reference_shapes(raw):
    """Aggregate reference-shape classes; never disclose hrefs or anchor values."""
    parser=archive.NoticeTables()
    parser.feed(raw.decode("utf-8",errors="strict"));parser.close()
    matches=[t for t in parser.tables if t["rows"] and t["rows"][0]==archive.structural.HEADER]
    if len(matches)!=1:return {"status":"TABLE_SCOPE_STOP"}
    counts=Counter();flags=Counter();total=0;failed=0
    for _,_,href,_ in parser.links[id(matches[0])]:
        total+=1
        try:
            archive.valid_url(href)
            counts["existing_guard_pass"]+=1
            continue
        except Exception:failed+=1
        if not isinstance(href,str) or len(href)>512:
            flags["href_missing_or_oversized"]+=1;continue
        try:u=urlsplit(urljoin(archive.structural.URL,href))
        except ValueError:
            flags["invalid_url_syntax"]+=1;continue
        if u.scheme!="https":flags["non_https"]+=1
        if u.netloc!="www.cms.gov":
            flags["bare_cms_host" if u.netloc=="cms.gov" else "other_origin"]+=1
        if u.query:flags["query_present"]+=1
        if u.fragment:flags["fragment_present"]+=1
        if not u.path.startswith("/files/document/"):
            flags["legacy_sites_default_files" if u.path.startswith("/sites/default/files/") else
                  "legacy_medicare_path" if u.path.startswith("/medicare/") else "other_path_prefix"]+=1
        if not u.path.lower().endswith(".pdf"):flags["non_pdf_suffix"]+=1
        if any(part in u.path.lower() for part in ("%2f","%5c","%2e","..")):flags["traversal_or_encoded_separator"]+=1
        if re.search(r"[^A-Za-z0-9./_%-]",u.path):
            flags["literal_space" if " " in u.path else "other_path_character"]+=1
        if re.search(r"(?i)%(?![0-9a-f]{2})",u.path):flags["malformed_percent_escape"]+=1
    return {"status":"AGGREGATE_ONLY","references":total,"failed_existing_guard":failed,
            "passed_existing_guard":counts["existing_guard_pass"],"nonexclusive_failure_flags":dict(sorted(flags.items()))}

OBSERVED_DIGEST="0e5c00ba6b5ef1834cd41b12a02db2bb98a7be5a61bc5e1dabe0b53bf9b200e6"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None

def extensionless_document_url(href):
    if not isinstance(href,str) or len(href)>512:return None
    try:u=urlsplit(urljoin(archive.structural.URL,href))
    except ValueError:return None
    if (u.scheme=="https" and u.netloc=="www.cms.gov" and not u.query and not u.fragment
            and re.fullmatch(r"/files/document/[A-Za-z0-9_-]{1,200}",u.path)):
        return u.geturl()
    return None

def verify_extensionless_heads(raw):
    if hashlib.sha256(raw).hexdigest()!=OBSERVED_DIGEST:
        return {"status":"SOURCE_DIGEST_CHANGED","head_requests":0}
    p=archive.NoticeTables();p.feed(raw.decode("utf-8",errors="strict"));p.close()
    matches=[t for t in p.tables if t["rows"] and t["rows"][0]==archive.structural.HEADER]
    if len(matches)!=1:return {"status":"TABLE_SCOPE_STOP","head_requests":0}
    rejected=[];passed=0
    for _,_,href,_ in p.links[id(matches[0])]:
        try:archive.valid_url(href);passed+=1
        except ValueError:rejected.append(extensionless_document_url(href))
    if passed!=27 or len(rejected)!=2 or None in rejected or len(set(rejected))!=2:
        return {"status":"REFERENCE_SHAPE_STOP","head_requests":0}
    out=[];opener=build_opener(NoRedirect())
    for url in rejected:
        try:
            req=Request(url,method="HEAD",headers={"Accept":"application/pdf","User-Agent":"FacilitySignal research qualification"})
            with opener.open(req,timeout=30) as response:
                ok=response.geturl()==url and response.status==200 and response.headers.get_content_type()=="application/pdf"
                out.append({"status":"PDF_MEDIA_CONFIRMED" if ok else "MEDIA_OR_ORIGIN_STOP",
                            "url_sha256":hashlib.sha256(url.encode()).hexdigest(),"http_status":response.status})
        except HTTPError as e:
            out.append({"status":"HTTP_STOP","http_status":e.code})
            break
        except Exception:
            out.append({"status":"TRANSPORT_STOP"})
            break
    return {"status":"HEADS_VERIFIED" if len(out)==2 and all(x["status"]=="PDF_MEDIA_CONFIRMED" for x in out) else "HEADS_NOT_QUALIFIED",
            "head_requests":len(out),"results":out,"pdf_bodies_retrieved":0}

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
    except ValueError as e:
        result["reference_contract_pass"]=False
        result["reference_stop_reason"]=REFERENCE_REASONS.get(str(e),"structural_or_other_guard")
        if result["reference_stop_reason"]=="reference_url_domain":
            result["reference_shapes"]=reference_shapes(raw)
            result["extensionless_head_probe"]=verify_extensionless_heads(raw)
    except Exception:
        result["reference_contract_pass"]=False
        result["reference_stop_reason"]="unclassified"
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
