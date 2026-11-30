"""Bounded public IRS metadata diagnostic. No Azure, source rows or downloads."""
import json
import urllib.error
from scripts.archive_irs_990_index import response, headers, URLS

def probe(year):
    url=URLS[year]
    snapshots={}
    for label,method in (("head_before","HEAD"),("get_headers","GET"),("head_after","HEAD")):
        with response(url,method) as r:
            if r.geturl()!=url:raise ValueError("unexpected response URL")
            snapshots[label]={"status":r.status,**headers(r),"content_encoding":r.headers.get("Content-Encoding","identity"),"media_type":r.headers.get_content_type()}
            # GET opened only for response metadata; no application-level body read.
    a,b,c=(snapshots[k] for k in ("head_before","get_headers","head_after"))
    return {"year":year,"snapshots":snapshots,"head_stable":a==c,
            "get_head_differing_fields":[k for k in a if a[k]!=b[k]],
            "publisher_body_bytes_read":0,"azure_operations":0}
if __name__=="__main__":
    try:
        print("IRS_2025_METADATA_DIAGNOSTIC",json.dumps(probe(2025),sort_keys=True),flush=True)
    except urllib.error.HTTPError as e:
        print("IRS_2025_METADATA_DIAGNOSTIC_FAILED",json.dumps({"http_status":e.code}),flush=True)
        raise SystemExit(1) from None
