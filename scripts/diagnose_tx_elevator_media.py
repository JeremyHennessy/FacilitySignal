"""Bounded official attachment diagnosis. No row values or identifiers are logged."""
import csv,hashlib,io,json,re,urllib.error,urllib.request
from collections import Counter
from scripts.archive_tx_elevator_institutional import URL,NoRedirect,MAX_BYTES,MAX_ROWS
def classify(data):
    result={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"bom_utf8":data.startswith(b"\xef\xbb\xbf"),"bom_utf16":data.startswith((b"\xff\xfe",b"\xfe\xff")),"nul_count":data.count(b"\x00"),"linefeed_count":data.count(b"\n"),"crlf_count":data.count(b"\r\n"),"non_ascii_bytes":sum(b>=128 for b in data),"raw_rows_retained":0}
    if data.startswith(b"PK\x03\x04"):result["shape"]="zip";return result
    if data.lstrip().lower().startswith((b"<!doctype html",b"<html",b"<head")):result["shape"]="html";return result
    for enc in ("ascii","utf-8-sig","utf-16"):
        if enc=="utf-16" and not result["bom_utf16"]:continue
        try:text=data.decode(enc,errors="strict")
        except UnicodeError:continue
        result["encoding"]=enc;profiles={}
        for delim,kind in [(",","comma"),("\t","tab"),("|","pipe"),(";","semicolon")]:
            widths=Counter();first=None;valid=True;n=0
            try:
                for n,row in enumerate(csv.reader(io.StringIO(text,newline=""),delimiter=delim,strict=True),1):
                    if n>MAX_ROWS:valid=False;break
                    if n==1:first=row
                    widths[len(row)]+=1
            except csv.Error:valid=False
            header=bool(first and len(first)>=3 and re.sub(r"[^a-z0-9]","",first[0].lower()) in {"id","tdlrid"} and "decal" in first[2].lower())
            profiles[kind]={"strict_complete":valid,"rows_including_possible_header":n,"width_counts":{str(k):v for k,v in sorted(widths.items())},"recognized_id_decal_header":header,"first_record_width":len(first) if first is not None else None}
        result["profiles"]=profiles;return result
    result["shape"]="unrecognized_encoding";return result
def main():
    req=urllib.request.Request(URL,headers={"User-Agent":"FacilitySignal institutional data research/1.0","Accept":"text/csv,application/octet-stream,text/plain","Accept-Encoding":"identity"})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=120) as res:
            media=res.headers.get_content_type();attachment=res.headers.get("Content-Disposition","").lower().startswith("attachment")
            if res.status!=200 or res.geturl()!=URL or not attachment or res.headers.get("Content-Encoding","identity").lower()!="identity":raise ValueError("response scope")
            if media!="application/force-download":raise ValueError("unexpected media")
            length=int(res.headers["Content-Length"]) if res.headers.get("Content-Length") else None
            if length is not None and not 0<length<=MAX_BYTES:raise ValueError("response bound")
            data=res.read(MAX_BYTES+1)
            if not 0<len(data)<=MAX_BYTES or length not in (None,len(data)):raise ValueError("transfer bound")
            result={"http_status":res.status,"media_type":media,"attachment":attachment,"content_length_present":length is not None,"exact_url":True,"etag":res.headers.get("ETag"),"last_modified":res.headers.get("Last-Modified"),**classify(data)}
        print("TX_ELEVATOR_ATTACHMENT_DIAGNOSTIC",json.dumps(result,sort_keys=True))
    except (urllib.error.URLError,ValueError) as e:
        print("TX_ELEVATOR_ATTACHMENT_DIAGNOSTIC",json.dumps({"type":type(e).__name__,"http_status":getattr(e,"code",None),"retained_rows":0}));raise SystemExit(1) from None
if __name__=="__main__":main()
