#!/usr/bin/env python3
"""Offline aggregate qualification of the exact CMS December 2 SFF posting.

Reads only the official PDF and the already published directory. Does not write
a row dataset, consume the held Care Compare flag, or publish a product feature.
Requires Poppler's pdftotext and the standard library.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree

PDF_SHA = "581c28e550f7c8114341a634514b95b25cd6099bf9c272adecdfe30e332a2d75"
DIR_SHA = "36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce"
DIRECTORY_RELEASE = "2026-10-28"
EDITION_DATE = "2026-12-02"
HEAD = re.compile(r"^\s*Table ([ABCD]): (.+)$", re.M)
ID = re.compile(r"[0-9][0-9A-Z]{5}\Z")
LEAD = re.compile(r"^\s*([0-9][0-9A-Z]{5})\s")
STATE_ZIP_PHONE = re.compile(
    r"\b([A-Z]{2})\s+[0-9]{5}(?:-[0-9]{4})?\s+"
    r"\(?[0-9]{3}\)?[- .]?[0-9]{3}[- .]?[0-9]{4}\b"
)
TABLE_SEQUENCE = "AABBBCDDDDDDDDD"
EXPECTED_ROWS = (50,38,49,51,29,3,50,50,50,50,50,50,50,50,41)

def require(condition, message):
    if not condition:
        raise ValueError(message)

def digest(path, expected):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == expected, "Input digest is not the reviewed edition")
    return data

def extracted(pdf, option):
    return subprocess.check_output(["pdftotext", option, str(pdf), "-"])

def indexed_directory(payload):
    p = json.loads(payload)
    require(p["source"] == "nursing" and p["release"] == DIRECTORY_RELEASE,
            "Unexpected directory identity")
    require(p["row_count"] == len(p["records"]) == 14686, "Unexpected directory count")
    exact, states = Counter(), defaultdict(set)
    for row in p["records"]:
        ccn, state = row["ccn"], row["state"]
        require(ID.fullmatch(ccn) and re.fullmatch(r"[A-Z]{2}", state), "Invalid directory key")
        exact[(state, ccn)] += 1
        states[ccn].add(state)
    return exact, states

def decision(state, ccn, exact, states):
    if exact[(state, ccn)] == 1:
        return "unique_state_ccn"
    if exact[(state, ccn)] > 1:
        return "ambiguous_state_ccn"
    if ccn in states:
        return "different_state_only"
    return "ccn_absent"

def parse(pdf, states, *, updated="December 2, 2026", sequence=TABLE_SEQUENCE,
          expected_rows=EXPECTED_ROWS, first_column_x=(51,53)):
    layout = extracted(pdf, "-layout").decode("utf-8").split("\f")
    if not layout[-1].strip():
        layout.pop()
    bbox = ElementTree.fromstring(extracted(pdf, "-bbox-layout")).findall(".//{*}page")
    require(len(layout) == len(bbox) == 18, "Unexpected page count")
    known = {state for substates in states.values() for state in substates}
    all_rows = []
    for page in range(4, 19):
        text, xml = layout[page-1], bbox[page-1]
        match = HEAD.findall(text)
        require(len(match) == 1 and match[0][0] == sequence[page-4],
                f"Unexpected table heading on page {page}")
        require(re.search(rf"^Updated {re.escape(updated)}\s+(?:Page )?{page-3}\s*$", text, re.M),
                f"Unexpected printed edition/page on page {page}")
        table = match[0][0]
        rows = []
        for line in text.splitlines():
            lead = LEAD.match(line)
            if not lead:
                continue
            ss = STATE_ZIP_PHONE.findall(line)
            require(len(ss) == 1 and ss[0] in known, f"No unambiguous state on page {page}")
            rows.append((table, ss[0], lead[1], page, len(rows)+1))
        # Independent extraction from physical first-column word boxes, not line regex.
        box_ids = [word.text for word in xml.findall(".//{*}word")
                   if first_column_x[0] <= float(word.attrib["xMin"]) <= first_column_x[1]
                   and ID.fullmatch(word.text or "")]
        require([r[2] for r in rows] == box_ids and len(rows) == expected_rows[page-4],
                f"Independent provider-column replay disagrees on page {page}")
        all_rows.extend(rows)
    return all_rows

def self_check():
    x = Counter({("AA","001234"):1,("BB","001234"):1,("AA","00A234"):2})
    y = {"001234":{"AA","BB"},"00A234":{"AA"}}
    require(decision("AA","001234",x,y) == "unique_state_ccn", "Unique case")
    require(decision("AA","00A234",x,y) == "ambiguous_state_ccn", "Duplicate exact key")
    require(decision("BB","00A234",x,y) == "different_state_only", "Wrong-state case")
    require(decision("AA","010234",x,y) == "ccn_absent", "Leading-zero negative")
    require(decision("AA","000234",x,y) == "ccn_absent", "Alpha-numeric rewrite negative")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("directory", type=Path)
    argv = parser.parse_args()
    self_check()
    digest(argv.pdf, PDF_SHA)
    exact, states = indexed_directory(digest(argv.directory, DIR_SHA))
    rows = parse(argv.pdf, states)
    all_tables = defaultdict(Counter)
    sets = defaultdict(set)
    for table, state, id_, page, ordinal in rows:
        all_tables[table]["rows"] += 1
        all_tables[table][decision(state, id_, exact, states)] += 1
        if not id_.isdigit():
            all_tables[table]["alphanumeric_ids"] += 1
        sets[(state,id_)].add(table)
    out = {
        "pdf_sha256": PDF_SHA, "directory_sha256": DIR_SHA,
        "publisher_edition_date": EDITION_DATE, "directory_release": DIRECTORY_RELEASE,
        "tables": {k: dict(v) for k,v in sorted(all_tables.items())},
        "rows_total": len(rows), "distinct_state_ccn": len(sets),
        "same_table_duplicate_rows": len(rows)-sum(map(len,sets.values())),
        "cross_table_keys_by_exact_table_combination": dict(Counter(
            "".join(sorted(v)) for v in sets.values() if len(v)>1)),
        "checked_pdf_pages": 15, "negative_identity_fixtures": 5,
        "publication": "aggregate audit only; no row data eligible for serving"
    }
    print(json.dumps(out, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
