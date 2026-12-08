"""Bounded, aggregate-only diagnosis of actual FS-061 financial lexical domain."""
import argparse,codecs,csv,io,json,re,urllib.request
from collections import Counter
from scripts import archive_hrsa_awarded_finance as fin
from scripts import archive_hrsa_grant_cohorts as prior
from build_combined import require
LIMIT=524288

def shape(value):
    s=value.strip()
    if not s:return "blank"
    sign="negative" if s.startswith("-") or (s.startswith("(") and s.endswith(")")) else "nonnegative"
    t=s[1:-1] if s.startswith("(") and s.endswith(")") else s.lstrip("+-")
    currency=t.startswith("$")
    if currency:t=t[1:]
    if re.fullmatch(r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?",t):
        whole,_,fraction=t.partition(".")
        digits=len(fraction)
        return ":".join((sign,"currency" if currency else "no_currency","grouped" if "," in whole else "plain",f"fraction_{digits}" if digits<=12 else "fraction_gt12"))
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?[eE][+-]?[0-9]+",t):
        return sign+":exponent"
    return "other"

def profile(data,headers):
    text=codecs.getincrementaldecoder("utf-8-sig")(errors="strict").decode(data,final=False)
    # Discard the incomplete final physical line; csv strict may then encounter
    # one partially downloaded multiline record. Never emit that record.
    text=text.rsplit("\n",1)[0]+"\n"
    reader=csv.reader(io.StringIO(text,newline=""),strict=True)
    head=next(reader);named,trailing=prior.header_contract(head)
    require(named==headers,"HRSA diagnostic exact header")
    counts=Counter();amount=Counter();year=Counter();old=Counter();n=0
    try:
        for values in reader:
            require(len(values)==len(named) or (trailing and len(values)==len(head) and values[-1]==""),
                    "HRSA diagnostic row width")
            n+=1;row=dict(zip(named,values[:len(named)]))
            if row["Grantee Type Description"].strip() not in fin.INSTITUTIONS:
                counts["excluded_class"]+=1;continue
            counts["eligible_class"]+=1
            amount[shape(row["Financial Assistance"])]+=1
            old[fin.money(row["Financial Assistance"])[1]]+=1
            y=row["Award Year"].strip()
            year["valid_four_digit" if re.fullmatch(r"[0-9]{4}",y) and 1900<=int(y)<=2100 else "other"]+=1
    except csv.Error:
        counts["truncated_multiline_record_omitted"]+=1
    require(n>0 and sum(amount.values())==sum(year.values())==counts["eligible_class"],
            "HRSA diagnostic count parity")
    return {"complete_sample_rows":n,"class_dispositions":dict(counts),
            "institutional_amount_lexical_shapes":dict(amount),
            "current_money_parser_dispositions":dict(old),
            "institutional_award_year_shapes":dict(year),
            "raw_values_retained":0,"full_edition_digest_recomputed":False}

def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true");a=p.parse_args()
    if a.self_test:
        assert shape("$1,234.00")=="nonnegative:currency:grouped:fraction_2"
        assert shape("12.3400")=="nonnegative:no_currency:plain:fraction_4"
        assert shape("-12.00")=="negative:no_currency:plain:fraction_2"
        assert shape("(12.00)")=="negative:no_currency:plain:fraction_2"
        assert shape("not a number")=="other"
        print("HRSA_MONEY_PREFIX_SELF_TEST_PASS");return
    proof=json.loads((prior.REPO/"research"/prior.EDITION_PINS["awarded"]).read_text())
    pin=proof["csv_receipt"];url=prior.SOURCES["awarded"][0]
    require(pin["url"]==url,"HRSA diagnostic source")
    headers={"Accept-Encoding":"identity","User-Agent":"FacilitySignal institutional data research/1.0"}
    opener=urllib.request.build_opener(prior.NoRedirect())
    def snapshot():
        with opener.open(urllib.request.Request(url,headers=headers,method="HEAD"),timeout=60) as r:
            return prior.response_meta(r,url,prior.SOURCES["awarded"][2])
    try:
        before=snapshot()
        with opener.open(urllib.request.Request(url,headers=headers),timeout=60) as r:
            meta=prior.response_meta(r,url,prior.SOURCES["awarded"][2])
            stable=(meta["etag"]==before["etag"] and meta["last_modified"]==before["last_modified"]
                    and meta["bytes"] in (None,before["bytes"]))
            require(stable,"HRSA diagnostic HEAD/GET validators changed")
            data=r.read(LIMIT)
        after=snapshot()
        require(before==after,"HRSA diagnostic HEAD edition changed")
        require(len(data)==LIMIT,"HRSA diagnostic prefix length")
        result=profile(data,[f["header"] for f in proof["profile"]["fields"]])
        pin_matches={"etag":before["etag"]==pin["etag"],
                     "last_modified":before["last_modified"]==pin["last_modified"],
                     "bytes":before["bytes"]==pin["bytes"]}
        print("HRSA_MONEY_PREFIX_DIAGNOSTIC",json.dumps({**result,"bytes_read":len(data),
                 "current_head_get_head_stable":True,"prior_pin_validator_matches":pin_matches,
                 "historical_edition_claim":False},sort_keys=True),flush=True)
    except Exception as e:
        print("HRSA_MONEY_PREFIX_FAILED",json.dumps({"type":type(e).__name__,"http_status":getattr(e,"code",None),
                 "detail":str(e) if isinstance(e,ValueError) and str(e).startswith("HRSA diagnostic ") else None}),flush=True)
        raise SystemExit(1) from None
if __name__=="__main__":main()
