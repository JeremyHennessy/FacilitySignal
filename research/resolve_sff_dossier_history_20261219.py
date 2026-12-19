#!/usr/bin/env python3
"""Research-only CMS Special Focus history model; no app imports, publishing, or row output."""
import argparse
from collections import Counter, defaultdict
import json
import re
from pathlib import Path

from compare_sff_publisher_history_20261219 import OCT
from qualify_sff_publisher_edition_20261219 import (
    DIR_SHA, PDF_SHA, ID, decision, digest, indexed_directory, parse, require,
)

OCTOBER = "2026-10-28"
DECEMBER = "2026-12-02"
SOURCES = {
    OCTOBER: (
        "https://www.cms.gov/files/zip/sff-list-archive-november-2026.zip",
        "SFF Posting with Candidate List -  October 2026.pdf", OCT[0]),
    DECEMBER: (
        "https://www.cms.gov/files/document/sff-posting-candidate-list-november-2026.pdf",
        None, PDF_SHA),
}
STATE = re.compile(r"[A-Z]{2}\Z")
NOTICE = "Historical CMS publication only; not a current compliance or program determination."


def build_edition(rows, exact, states):
    results = defaultdict(list)
    locators = set()
    table_keys = set()
    for table, state, ccn, page, ordinal in rows:
        require(type(page) is int and type(ordinal) is int and page in range(4,19)
                and ordinal > 0 and table in ("A", "B", "C", "D"),
                "Invalid source row")
        require(STATE.fullmatch(state) and ID.fullmatch(ccn)
                and decision(state, ccn, exact, states) == "unique_state_ccn",
                "Not an exact admitted directory identity")
        require((page,ordinal) not in locators, "Duplicate source locator")
        require((state,ccn,table) not in table_keys, "Duplicate table membership")
        locators.add((page,ordinal))
        table_keys.add((state,ccn,table))
        results[(state,ccn)].append({"table":table,"pdf_page":page,"row_on_page":ordinal})
    return {key:sorted(value,key=lambda x:(x["pdf_page"],x["row_on_page"]))
            for key,value in results.items()}


def lookup(state, ccn, edition_indexes, exact, states):
    if not (isinstance(state,str) and isinstance(ccn,str) and
            STATE.fullmatch(state) and ID.fullmatch(ccn)):
        return {"identity":"invalid_literal_key","editions":[],"comparison":None,"notice":NOTICE}
    identity = decision(state,ccn,exact,states)
    if identity != "unique_state_ccn":
        return {"identity":identity,"editions":[],"comparison":None,"notice":NOTICE}
    views = []
    sets = []
    for published,(url,member,sha) in SOURCES.items():
        if published not in edition_indexes:
            entries = []
            status = "edition_unavailable"
            sets.append(None)
        else:
            entries = [dict(row) for row in edition_indexes[published].get((state,ccn),[])]
            status = "listed_in_edition" if entries else "not_listed_in_this_edition"
            sets.append(frozenset(row["table"] for row in entries))
        for row in entries:
            # The October member is not a direct PDF. Do not append a fake page link.
            row["url"] = f"{url}#page={row['pdf_page']}" if member is None else url
        views.append({"published_on":published,"observation":status,"evidence":entries,
                      "publisher_url":url,"archive_member":member,"pdf_sha256":sha})
    before,after=sets
    change=(None if before is None or after is None else
            "same_published_table_set" if before and before==after else
            "different_published_table_sets" if before and after else
            "listed_in_earlier_edition_only" if before else
            "listed_in_later_edition_only" if after else "not_listed_in_either_edition")
    return {"identity":identity,"editions":views,"comparison":change,"notice":NOTICE}


def self_check():
    s = "XX"
    exact=Counter({(s,"012345"):1,("YY","012345"):1,(s,"00A234"):1,(s,"012346"):2})
    states={"012345":{s,"YY"},"00A234":{s},"012346":{s}}
    ix=build_edition([("A",s,"012345",4,1),("D",s,"012345",10,1),
                      ("D","YY","012345",10,2)],exact,states)
    matched=lookup(s,"012345",{OCTOBER:ix,DECEMBER:{}},exact,states)
    assert [x["table"] for x in matched["editions"][0]["evidence"]]==["A","D"]
    assert matched["editions"][0]["archive_member"] and all(
        "#" not in x["url"] for x in matched["editions"][0]["evidence"])
    assert matched["comparison"]=="listed_in_earlier_edition_only"
    assert lookup(s,"012345",{OCTOBER:ix},exact,states)["comparison"] is None
    assert lookup("YY","012345",{OCTOBER:ix},exact,states)["editions"][0]["evidence"][0]["table"]=="D"
    assert lookup("YY","00A234",{OCTOBER:ix},exact,states)["identity"]=="different_state_only"
    assert lookup(s,"012346",{OCTOBER:ix},exact,states)["identity"]=="ambiguous_state_ccn"
    assert lookup(s,"12345",{OCTOBER:ix},exact,states)["identity"]=="invalid_literal_key"
    assert lookup(s,12345,{OCTOBER:ix},exact,states)["identity"]=="invalid_literal_key"
    assert lookup(s,"000000",{OCTOBER:ix},exact,states)["identity"]=="ccn_absent"
    assert lookup(s,"00A234",{DECEMBER:ix},exact,states)["editions"][0]["observation"]=="edition_unavailable"
    assert lookup(s,"012345",{DECEMBER:ix},exact,states)["editions"][1]["evidence"][1]["url"].endswith("#page=10")
    for bad in ([("A",s,"012345",4,1),("B",s,"012345",4,1)],
                [("A",s,"012345",4,1),("A",s,"012345",4,2)],
                [("D","YY","00A234",10,1)],[("A",s,"012346",4,1)],
                [("X",s,"012345",4,1)],[("A",s,"012345",3,1)]):
        try:
            build_edition(bad,exact,states)
        except ValueError:
            pass
        else:
            raise AssertionError("bad occurrence accepted")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ("october_pdf","december_pdf","directory"):
        ap.add_argument(key,nargs="?",type=Path)
    a=ap.parse_args()
    self_check()
    if not any(vars(a).values()):
        print("18 synthetic routing and rejection checks passed")
        return
    require(all(vars(a).values()),"Pass both edition PDFs and the pinned directory")
    digest(a.october_pdf,OCT[0])
    digest(a.december_pdf,PDF_SHA)
    exact,states=indexed_directory(digest(a.directory,DIR_SHA))
    before=parse(a.october_pdf,states,updated=OCT[1],sequence=OCT[2],
                 expected_rows=OCT[3],first_column_x=OCT[4])
    after=parse(a.december_pdf,states)
    idx={OCTOBER:build_edition(before,exact,states),DECEMBER:build_edition(after,exact,states)}
    # Independent full replay: original source tuple includes edition, literal identity
    # and physical row locator. Compare against the result across the entire directory.
    expected=Counter((stamp,state,ccn,table,page,ordinal)
                     for stamp,rows in ((OCTOBER,before),(DECEMBER,after))
                     for table,state,ccn,page,ordinal in rows)
    replay=Counter()
    dispositions=Counter()
    missing_edition_checked=0
    for (state,ccn),n in exact.items():
        view=lookup(state,ccn,idx,exact,states)
        dispositions[view["comparison"]]+=1
        require(view["identity"]=="unique_state_ccn" and n==1,"Directory identity not unique")
        for edition in view["editions"]:
            date=edition["published_on"]
            for item in edition["evidence"]:
                replay[(date,state,ccn,item["table"],item["pdf_page"],item["row_on_page"])]+=1
                expected_url=edition["publisher_url"] if edition["archive_member"] is not None \
                    else f"{edition['publisher_url']}#page={item['pdf_page']}"
                require(item["url"]==expected_url,"Unexpected locator")
        partial=lookup(state,ccn,{DECEMBER:idx[DECEMBER]},exact,states)
        require(partial["comparison"] is None
                and partial["editions"][0]["observation"]=="edition_unavailable",
                "Missing source mislabeled")
        missing_edition_checked+=1
    require(replay==expected,"Dossier dropped, duplicated, or substituted a source occurrence")
    require(dispositions=={
        "same_published_table_set":569,"different_published_table_sets":18,
        "listed_in_earlier_edition_only":56,"listed_in_later_edition_only":58,
        "not_listed_in_either_edition":13985},"Unexpected historical comparison counts")
    print(json.dumps({"directory_routes":len(exact),"source_rows_replayed":sum(replay.values()),
          "missing_edition_refused":missing_edition_checked,
          "comparison_counts":dispositions},sort_keys=True,indent=2))


if __name__=="__main__":
    main()
