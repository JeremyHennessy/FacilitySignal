"""One bounded official export media diagnostic; no row retention or content logging."""
import csv,io,json,re,urllib.error,urllib.request
from scripts.archive_tx_elevator_institutional import URL,NoRedirect

def main():
    req=urllib.request.Request(URL,headers={"User-Agent":"FacilitySignal institutional data research/1.0","Accept":"text/csv,application/octet-stream,text/plain","Accept-Encoding":"identity"})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=90) as res:
            prefix=res.read(16384)
            media=res.headers.get_content_type()
            media=media if re.fullmatch(r"[a-z0-9.+-]+/[a-z0-9.+-]+",media) else "unrecognized"
            attachment=res.headers.get("Content-Disposition","").lower().startswith("attachment")
            shape="unrecognized"
            if prefix.lstrip().lower().startswith((b"<!doctype html",b"<html",b"<head")):shape="html"
            elif prefix.startswith(b"PK\x03\x04"):shape="zip"
            else:
                try:
                    # Complete first lines only, never report actual field values.
                    lines=prefix.decode("ascii","strict").splitlines()[:-1]
                    rows=list(csv.reader(io.StringIO("\n".join(lines)),strict=True))
                    if len(rows)>=2 and all(len(r)==19 for r in rows):shape="19_field_ascii_csv_prefix"
                except (UnicodeError,csv.Error):pass
            print("TX_ELEVATOR_MEDIA_DIAGNOSTIC",json.dumps({"http_status":res.status,"exact_url":res.geturl()==URL,"media_type":media,"attachment":attachment,"content_length_present":res.headers.get("Content-Length") is not None,"prefix_shape":shape,"retained_rows":0},sort_keys=True))
    except (urllib.error.URLError,ValueError) as e:
        print("TX_ELEVATOR_MEDIA_DIAGNOSTIC",json.dumps({"type":type(e).__name__,"http_status":getattr(e,"code",None),"retained_rows":0}))
        raise SystemExit(1) from None
if __name__=="__main__":main()
