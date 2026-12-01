"""Archive the separate official CMS civil monetary penalty notice index.

Native index rows and action-date mentions are distinct grains, not current
penalties or findings. No PDFs fetched; no amounts, person names, or property
equivalence inferred. Source names are retained only in the private projection.
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urljoin
from urllib.request import Request, urlopen

import azure_national_archive as a
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage
from scripts import azure_verified_extension as ext
from scripts import qualify_cms_cmp_notice_index as structural

KEY = "cms-hpt-cmp-notice-index"
EXPECTED_ROWS = 28
EXPECTED_MENTIONS = 29
PRIOR_DIGEST = "02508fbbd628cb35ac1aa0d9179888521c7d416f8eeae5d1c9757b1ac8044cb0"
PAGE_EDITION = "11/24/2026 08:17 AM"
LIMIT = "Official historical notice-index rows and associated action-date references only; index review marker is not appeal adjudication or current compliance. No PDFs, monetary amounts or facility links inferred."


class NoticeTables(structural.Tables):
    def __init__(self):
        super().__init__()
        self.links = {}
        self.anchor = None

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        if tag == "table":
            self.links[id(self.stack[-1])] = []
        if tag == "a" and self.stack:
            t = self.stack[-1]
            if t["cell"] is not None and t["row"] is not None:
                require(self.anchor is None, "nested notice anchor")
                href = dict(attrs).get("href")
                self.anchor = [id(t),len(t["rows"]),len(t["row"]),href,[]]

    def handle_data(self, data):
        super().handle_data(data)
        if self.anchor is not None:
            self.anchor[-1].append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.anchor is not None:
            table, row, cell, href, text = self.anchor
            self.links[table].append((row,cell,href,structural.norm("".join(text))))
            self.anchor = None
        super().handle_endtag(tag)


def valid_url(href):
    require(isinstance(href,str) and len(href)<=512, "notice URL")
    u = urlsplit(urljoin(structural.URL,href))
    require(u.scheme=="https" and u.netloc=="www.cms.gov" and not u.query and not u.fragment
            and re.fullmatch(r"/files/document/[A-Za-z0-9._%-]+\.pdf",u.path,re.I)
            and not any(part in u.path.lower() for part in ("%2f","%5c","%2e","..")), "qualified official PDF reference")
    return u.geturl()


def parse(raw, expected_rows=EXPECTED_ROWS, expected_mentions=EXPECTED_MENTIONS, expected_review=1, expected_multi=1):
    probe=structural.qualify(raw)
    require(probe["notice_index_rows"]==expected_rows and probe["action_date_mentions"]==expected_mentions
            and probe["under_review_marker_rows"]==expected_review and probe["multi_action_date_rows"]==expected_multi,"prior index grain")
    parser=NoticeTables()
    parser.feed(raw.decode("utf-8",errors="strict"))
    parser.close()
    require(parser.anchor is None,"unclosed anchor")
    matches=[t for t in parser.tables if t["rows"] and t["rows"][0]==structural.HEADER]
    require(len(matches)==1,"one native index table")
    table=matches[0]
    native=table["rows"][1:]
    links={}
    for row,cell,href,anchor in parser.links[id(table)]:
        require(row>=1 and cell==0,"unexpected notice link position")
        tokens=structural.TOKEN.findall(anchor)
        require(len(tokens)==1 and not structural.TOKEN.sub("",anchor).strip(),"notice anchor date")
        links.setdefault(row,[]).append((tokens[0],valid_url(href)))
    rows=[]
    for ordinal, (actions,name,effective) in enumerate(native,1):
        require(name.strip() and len(name)<=300 and not re.search(r"(?i)https?://|mailto:|@|[<>]",name),"institutional index name")
        dates=structural.TOKEN.findall(actions)
        refs=links.get(ordinal,[])
        require([x[0] for x in refs]==dates,"one official document reference per action date")
        review=bool(re.search(r"\bunder review\b",name,re.I))
        rows.append((ordinal,name,effective,int(review),refs))
    require(set(links)==set(range(1,expected_rows+1)),"notice link scope")
    require(len({url for row in rows for _,url in row[-1]})==expected_mentions,"document reference uniqueness")
    return rows


def project(rows, db_path):
    require(not db_path.exists(),"fresh projection")
    with closing(sqlite3.connect(db_path)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript("""CREATE TABLE notice_index(
            ordinal INTEGER PRIMARY KEY, reported_hospital_label TEXT NOT NULL,
            effective_date TEXT NOT NULL, under_review_marker INTEGER NOT NULL);
            CREATE TABLE action_references(
            ordinal INTEGER NOT NULL REFERENCES notice_index(ordinal),
            reference_ordinal INTEGER NOT NULL, action_date TEXT NOT NULL,
            official_pdf_url TEXT NOT NULL, PRIMARY KEY(ordinal,reference_ordinal));""")
        with db:
            db.executemany("INSERT INTO notice_index VALUES(?,?,?,?)",[r[:4] for r in rows])
            db.executemany("INSERT INTO action_references VALUES(?,?,?,?)",[(r[0],i,day,url) for r in rows for i,(day,url) in enumerate(r[-1],1)])


def reconcile(path, expected_rows=EXPECTED_ROWS, expected_mentions=EXPECTED_MENTIONS, expected_review=1, expected_multi=1):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"notice_index","action_references"},"native projection scope")
        refs={}
        for ordinal,ref,day,url in db.execute("SELECT * FROM action_references ORDER BY ordinal,reference_ordinal"):
            arr=refs.setdefault(ordinal,[])
            require(ref==len(arr)+1 and date.fromisoformat(day).isoformat()==day and valid_url(url)==url,"reference identity")
            arr.append((day,url))
        rows=[]; years=Counter(); eff_years=Counter()
        for ordinal,name,effective,marker in db.execute("SELECT * FROM notice_index ORDER BY ordinal"):
            require(ordinal==len(rows)+1 and name.strip() and len(name)<=300 and not re.search(r"(?i)https?://|mailto:|@|[<>]",name),"native row identity")
            d=date.fromisoformat(effective)
            require(d.isoformat()==effective and marker==int(bool(re.search(r"\bunder review\b",name,re.I))),"native effective/review marker")
            mentions=refs.pop(ordinal,[])
            require(mentions and all(date.fromisoformat(day)>=d for day,_ in mentions),"action date chronology")
            rows.append((ordinal,name,effective,marker,mentions))
            years.update(day[:4] for day,_ in mentions);eff_years[effective[:4]]+=1
        n=len(rows);m=sum(len(r[-1]) for r in rows)
        require(not refs and n==expected_rows and m==expected_mentions==len({url for row in rows for _,url in row[-1]}),"index population")
        require(sum(r[3] for r in rows)==expected_review and sum(len(r[-1])>1 for r in rows)==expected_multi,"index marker partition")
        return rows,{"source_observations":n,"stored_rows":n,"notice_index_rows":n,"action_date_mentions":m,
            "distinct_pdf_references":m,"under_review_marker_rows":expected_review,"multi_action_date_rows":expected_multi,
            "action_date_mentions_by_year":dict(sorted(years.items())),"effective_date_rows_by_year":dict(sorted(eff_years.items())),
            "pdfs_retrieved":0,"monetary_amounts_retained":0,"confirmed_property_links":0,"public_promotion":False,"limits":LIMIT}


def retrieve_page():
    req=Request(structural.URL,headers={"Accept":"text/html","User-Agent":"FacilitySignal research qualification"})
    with urlopen(req,timeout=45) as response:
        require(response.geturl()==structural.URL and response.headers.get_content_type()=="text/html","official index response")
        raw=response.read(structural.MAX_BYTES+1)
    require(0<len(raw)<=structural.MAX_BYTES,"index byte bound")
    return raw


def fetch():
    raw=retrieve_page()
    # Pin the previously verified source edition. A changed HTML response is
    # evidence requiring review, not authority to silently accept a new edition.
    digest=hashlib.sha256(raw).hexdigest()
    require(digest==PRIOR_DIGEST,"prior publisher HTML digest changed")
    require(PAGE_EDITION.encode() in raw,"publisher edition marker")
    return raw


def require_empty_release(store,digest):
    """Do not reacquire or alter a release with incomplete prior payloads."""
    prefix=storage.prefix_for(KEY,digest)+"/files"
    require(not list(store.list(prefix)),"incomplete prior payloads; recovery required")


def independent(store,national,root,digest):
    rec=storage.existing(store,KEY,digest)
    require(rec is not None and rec["base_receipt_sha256"]==national["receipt_sha256"],"archive lineage")
    pins={f["path"]:f for f in rec["files"]};prefix=rec["payload_prefix"]
    db=root/"restored.sqlite3";audit_path=root/"restored-audit.json"
    ext.fetch_verified(store,prefix+"/projection.sqlite3",pins["projection.sqlite3"],db)
    ext.fetch_verified(store,prefix+"/audit.json",pins["audit.json"],audit_path)
    audit=json.loads(audit_path.read_bytes())
    require(audit["publisher"]==rec["publisher"] and audit["projection_sha256"]==sha(db)
            and audit["projection_bytes"]==db.stat().st_size,"private audit pin")
    rows,summary=reconcile(db)
    require(summary==audit["summary"]==rec["summary"] and rec["publisher"]["sha256"]==digest
            and rec["publisher"]["index_rows_sha256"]==hashlib.sha256(a.encode(rows)).hexdigest(),"restored index semantics")
    ext.unchanged(store,national)
    return rec


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt",type=Path,required=True);p.add_argument("--restore-sha256")
    args=p.parse_args()
    stage = "receipt_preflight"
    try:
        require(not args.receipt.exists(),"fresh receipt")
        stage = "environment_preflight"
        a.run_key(os.environ);os.umask(0o077)
        stage = "storage_initialization"
        store=storage.SourceAzure(os.environ)
        try:
            stage = "national_manifest_read"
            national=storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="cms-cmp-notice-index-") as td:
                root=Path(td);downloads=0
                if args.restore_sha256:
                    digest=args.restore_sha256;require(digest==PRIOR_DIGEST,"source edition pin")
                else:
                    digest=PRIOR_DIGEST
                    stage = "existing_release_lookup"
                    prior=storage.existing(store,KEY,digest)
                    if prior is None:
                        stage = "partial_archive_preflight"
                        require_empty_release(store,digest)
                        stage = "publisher_fetch_and_pin"
                        raw=fetch();downloads=1
                        stage = "native_index_parse"
                        rows=parse(raw)
                        stage = "private_projection"
                        db=root/"projection.sqlite3";project(rows,db)
                        stage = "local_reconciliation"
                        restored,summary=reconcile(db)
                        require(rows==restored,"source/projected row parity")
                        meta={"kind":"cms_hpt_cmp_notice_index","url":structural.URL,"publisher_page_modified":PAGE_EDITION,
                              "sha256":digest,"bytes":len(raw),"retrieved_at":datetime.now(timezone.utc).isoformat(),
                              "index_rows_sha256":hashlib.sha256(a.encode(rows)).hexdigest(),"prior_structural_run":46739909282,
                              "raw_html_retained":False}
                        audit={"publisher":meta,"summary":summary,"projection_sha256":sha(db),"projection_bytes":db.stat().st_size,
                               "reuse_review":"pending","limits":LIMIT}
                        stage = "immutable_archive_publish"
                        storage.publish(store,KEY,meta,db,audit,root,national)
                stage = "independent_archive_readback"
                rec=independent(store,national,root,digest)
            out={"status":"PASS","source_sha256":digest,"publisher_downloads":downloads,"pdfs_retrieved":0,
                 "receipt":rec,"independent_sqlite_reconciliation":True,"public_promotion":False}
            stage = "receipt_write"
            with args.receipt.open("xb") as f:f.write(a.encode(out))
            print("FACILITYSIGNAL_CMP_INDEX_ARCHIVE",json.dumps(out,sort_keys=True),flush=True)
        finally:store.close()
    except Exception:
        p.exit(1,f"CMS CMP index archive stopped at {stage}; no notice values emitted, no public acceptance.\n")


if __name__=="__main__":main()
