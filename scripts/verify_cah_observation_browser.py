"""Rendered CAH exact-row acceptance. Run only with an authorized candidate site and installed Playwright."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, urlunsplit

from playwright.sync_api import expect, sync_playwright
WIDTHS = (390, 768, 1024, 1440, 1920, 2560, 3440)
EDITION = "3155a2152874f5b89767de4834b6e500dcaeed78020a6350b6078c824089c386"
PIN = "ee1bbc91c01ead95af58838a1d6c4733fdbd0aff5e91e5662441618cd8a3dd38"

def read(path, digest):
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest, path
    return json.loads(raw)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("candidate_product", help="Exact local or authorized candidate /product/ URL, without a query or fragment")
    parser.add_argument("source_web", type=Path)
    args=parser.parse_args()
    site=urlsplit(args.candidate_product)
    assert site.scheme in {"https","http"} and site.path.endswith("/product/") and not site.query and not site.fragment
    pack=args.source_web/"cms-qcor-cah"
    meta=read(pack/"manifest.json",PIN)
    assert meta["source"]["source_sha256"] == EDITION
    source=read(pack/"shards/AK.json",meta["shards"]["AK"]["sha256"])
    rows={row[0]:row for row in source["rows"]}
    field_names=meta["source"]["fields"]
    def url(query="", fragment=""):
        return urlunsplit((site.scheme,site.netloc,site.path,query,fragment))
    def exact(ordinal):
        return f"cah-regulatory?shard=AK&row={ordinal}&edition=FS-023&sha={EDITION}"
    cases=(318, 239, 320, 323)
    assert rows[318][11:13] == ["memo","no_ccn_candidate"]
    assert rows[239][12] == "one_exact_ccn_state_candidate"
    assert rows[320][11:13] == ["nonmemo_tag","no_ccn_candidate"]
    assert rows[323][6] is None
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for width in WIDTHS:
            context=browser.new_context(viewport={"width":width,"height":900},accept_downloads=True)
            page=context.new_page()
            sec=page.locator("#cah-history")
            for query, ordinal in (("",239),("utm_source=cah_acceptance",318),("utm_source=cah_acceptance",320),("utm_source=cah_acceptance",323)):
                page.goto(url(query,"cah-regulatory?state=AK&q="+str(ordinal)),wait_until="domcontentloaded")
                expect(sec).to_have_attribute("data-ready","true")
                rowlink=sec.get_by_role("link",name=f"Open exact CAH observation {ordinal}",exact=True)
                expect(rowlink).to_be_visible()
                rowlink.click()
                expect(sec.get_by_role("heading",name=f"Exact CAH observation {ordinal}")).to_be_visible()
                expect(sec).to_have_attribute("data-ready","true")
                assert parse_qs(urlsplit(page.url).fragment.split("?",1)[1]) == {"shard":["AK"],"row":[str(ordinal)],"edition":["FS-023"],"sha":[EDITION]}
                expected=["Not retained" if x is None else str(x) for x in rows[ordinal]]
                assert sec.locator("tbody td:nth-child(2)").all_text_contents() == expected
                expect(sec.get_by_role("link",name="Open containing CAH survey group")).to_be_visible()
                expect(sec.get_by_role("link",name="Open historical hospital candidate")).to_have_count(int(rows[ordinal][12]=="one_exact_ccn_state_candidate"))
                with page.expect_download() as download:
                    sec.get_by_role("button",name="Export this CAH observation").click()
                with download.value.path().open(newline="",encoding="utf-8-sig") as handle:
                    contents=list(csv.DictReader(handle))
                assert len(contents)==1
                assert [contents[0][k] for k in field_names] == ["" if x is None else str(x) for x in rows[ordinal]]
                assert contents[0]["exact_observation_url"] == url("",exact(ordinal))
                page.go_back()
                expect(rowlink).to_be_visible()
                page.go_forward()
                expect(sec.get_by_role("heading",name=f"Exact CAH observation {ordinal}")).to_be_visible()
                page.reload(wait_until="domcontentloaded")
                expect(sec).to_have_attribute("data-ready","true")
            for bad in (exact(318)+"&row=319",exact(318).replace("shard=AK","shard=AL"),exact(318).replace(EDITION,"0"*64)):
                page.goto(url("",bad),wait_until="domcontentloaded")
                expect(sec).to_have_attribute("data-ready","invalid")
                expect(sec.locator("table")).to_have_count(0)
            page.goto(url("",exact(318)),wait_until="domcontentloaded")
            sec.get_by_role("link",name="Open containing CAH survey group").click()
            expect(sec.get_by_role("heading",name="Exact reported CAH survey",exact=True)).to_be_visible()
            expect(sec.get_by_role("link",name="Open exact CAH observation 318")).to_be_visible()
            group_ref=f"cah-regulatory?state=CA&ccn=051303&event=C22E21&date=2014-02-13&edition={EDITION}"
            page.goto(url("utm_source=cah_acceptance",group_ref),wait_until="domcontentloaded")
            history=page.locator("#cah-earlier-tag-history")
            selector=history.get_by_role("combobox",name="Tag and tag type in this survey group")
            selector.select_option(label="K0018 · standard")
            group=history.get_by_role("row").filter(has_text="2J7421")
            expect(group.get_by_role("link",name="2J7421",exact=True)).to_be_visible()
            for ordinal in (2859,2860):
                cited=group.get_by_role("link",name=f"Open exact earlier CAH observation {ordinal}",exact=True)
                expect(cited).to_be_visible()
                cited.click()
                expect(sec.get_by_role("heading",name=f"Exact CAH observation {ordinal}")).to_be_visible()
                assert parse_qs(urlsplit(page.url).fragment.split("?",1)[1])["shard"]==["CA"]
                page.go_back()
                expect(cited).to_be_visible()
                assert selector.locator("option:checked").inner_text()=="K0018 · standard"
            context.close()
        browser.close()
    print("CAH_OBSERVATION_BROWSER_PASS",WIDTHS)

if __name__ == "__main__":
    main()
