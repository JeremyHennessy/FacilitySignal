"""Bounded public FS-022 report-control qualification; no query submission or retained rows."""
import argparse
import hashlib
import json
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit, urljoin
from urllib.request import Request, build_opener, HTTPRedirectHandler

URL = "https://qcor.cms.gov/Deficiency_Count_Hospitals"
MAX_BYTES = 2 * 1024 * 1024
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.:\[\]-]{0,79}\Z")
PATH = re.compile(r"/[A-Za-z0-9_./-]{1,160}\Z")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def endpoint(value):
    p = urlsplit(urljoin(URL, value or URL))
    require(p.scheme == "https" and p.netloc == "qcor.cms.gov" and PATH.fullmatch(p.path)
            and ".." not in p.path.split("/") and not p.query and not p.fragment,
            "unexpected report endpoint")
    return p.path


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Forms(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.forms = []
        self.form = None
        self.select = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            require(self.form is None, "nested report form")
            self.form = {"method": (a.get("method") or "get").lower(), "action": a.get("action"),
                         "controls": [], "hidden_inputs": 0}
        if self.form is None:
            return
        if tag == "select":
            require(self.select is None, "nested report select")
            self.select = {"kind": "select", "name": a.get("name"), "multiple": "multiple" in a,
                           "option_count": 0}
            self.form["controls"].append(self.select)
        elif tag == "option" and self.select is not None:
            self.select["option_count"] += 1
        elif tag == "input":
            kind = (a.get("type") or "text").lower()
            if kind == "hidden":
                self.form["hidden_inputs"] += 1
            elif kind in {"checkbox", "radio", "submit", "button", "reset", "text"}:
                self.form["controls"].append({"kind":kind,"name":a.get("name")})
        elif tag == "button":
            self.form["controls"].append({"kind":"button","name":a.get("name")})
    def handle_endtag(self, tag):
        if tag == "select":
            self.select = None
        elif tag == "form" and self.form is not None:
            require(self.select is None, "unclosed report select")
            self.forms.append(self.form)
            self.form = None


def qualify(raw):
    require(0 < len(raw) <= MAX_BYTES, "report byte bound")
    parser = Forms()
    parser.feed(raw.decode("utf-8", errors="strict"))
    parser.close()
    require(parser.form is None, "unclosed report form")
    candidates = [f for f in parser.forms
                  if sum(c["kind"] == "select" for c in f["controls"]) >= 4
                  and any(c["kind"] == "checkbox" for c in f["controls"])]
    require(len(candidates) == 1, "one report criteria form")
    f = candidates[0]
    require(f["method"] in {"get", "post"}, "report method")
    require(len(f["controls"]) <= 100 and f["hidden_inputs"] <= 100, "control bound")
    for c in f["controls"]:
        require(c["name"] is None or NAME.fullmatch(c["name"]), "control name domain")
        if c["kind"] == "select":
            require(0 <= c["option_count"] <= 5000, "option bound")
    return {"status":"REPORT_CONTRACT_QUALIFIED","source_id":"FS-022","source":URL,
            "html_sha256":hashlib.sha256(raw).hexdigest(),"html_bytes":len(raw),
            "method":f["method"],"same_origin_action_path":endpoint(f["action"]),
            "controls":f["controls"],"hidden_input_count":f["hidden_inputs"],
            "query_submissions":0,"retained_source_rows":0,"azure_writes":0,"public_promotion":False,
            "scope":"Report form contract only; no hidden names or values, option values, query result rows or current compliance assertions."}


def acquire():
    req = Request(URL, headers={"Accept":"text/html","User-Agent":"FacilitySignal research qualification"})
    with build_opener(NoRedirect()).open(req, timeout=45) as r:
        require(r.geturl()==URL and r.headers.get_content_type()=="text/html","official report response")
        return qualify(r.read(MAX_BYTES+1))


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--actual",action="store_true",required=True)
    p.parse_args()
    print("FACILITYSIGNAL_FS022_REPORT_CONTRACT",json.dumps(acquire(),sort_keys=True))
