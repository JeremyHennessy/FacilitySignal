#!/usr/bin/env python3
"""Compare CMS's 2024 national CLIA tables with pinned public QCOR survey facts."""
import argparse
from collections import Counter, defaultdict
from datetime import date as Date
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import json
import re
import sqlite3
import subprocess

PDF_SHA = "14b9659801a071b4e65a6d70baf4419d05506d34d663113a369fe8ca46ae191e"
MANIFEST_SHA = "805a4ef4baaadb6c48335a22717ba8a5813ed4d6d30e41f9ae59a4d8ab8b3cfb"
TAB = re.compile(r"^D[0-9]{4}\b", re.M)
# Independently transcribed from the two reviewed publisher renders. Do not sort the publisher rows.
TABLES = {
    "standard": "D5413:818:5.0 D5209:778:4.8 D5401:635:3.9 D5403:609:3.7 D5417:607:3.7 "
                "D5217:548:3.4 D5421:451:2.8 D6016:451:2.8 D5429:449:2.8 D5805:417:2.6",
    "condition": "D2016:738:4.39 D6000:709:4.22 D6076:388:2.31 D5400:340:2.02 D2000:218:1.30 "
                 "D6063:182:1.08 D6033:189:1.13 D6168:172:1.02 D6108:110:0.65 D5300:82:0.49"
}

# The exact pinned edition lays out the citation at zero-based column 24 on
# BOTH pages. The date/citation map was independently read from the two rendered pages.
CITATION_COL = 24
CITATION_TOKEN = re.compile(r"493\.\d+(?:\([A-Za-z0-9]+\))*(?=\s|$)")
RENDERED_CITATIONS = dict(item.split(":") for item in (
    "D5413:493.1252(b) D5209:493.1235 D5401:493.1251(a) D5403:493.1251(b) D5417:493.1252(d) "
    "D5217:493.1236(c)(1) D5421:493.1253(b)(1) D6016:493.1407(e)(4)(i) D5429:493.1254(a)(1) "
    "D5805:493.1291(c) D2016:493.803 D6000:493.1403 D6076:493.1441 D5400:493.1250 "
    "D2000:493.801 D6063:493.1421 D6033:493.1409 D6168:493.1487 D6108:493.1447 D5300:493.1240"
).split())

def check(ok, reason):
    if not ok:
        raise ValueError(reason)

def digest(raw):
    return sha256(raw).hexdigest()

def citation_cell(row, tag):
    cells = [m.group() for line in row.splitlines()
             if (m := CITATION_TOKEN.match(line, CITATION_COL))]
    check(len(cells) == 1, f"Missing or ambiguous publisher citation cell: {tag}")
    check(cells[0] == RENDERED_CITATIONS.get(tag), f"Publisher citation render mismatch: {tag}")
    return cells[0]

def publication(pdf):
    check(digest(pdf.read_bytes()) == PDF_SHA, "Unrecognized PDF edition")
    layout = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"]).decode()
    pages = [p for p in layout.split("\f") if p.strip()]
    check(len(pages) == 2, "Unexpected table count")
    data = {}
    for page, (level, cells) in enumerate(TABLES.items(), 1):
        source = pages[page - 1]
        check("Year 2024" in source and (level.capitalize() + "-Level Deficiencies") in source,
              "Unexpected table scope")
        cuts = list(TAB.finditer(source))
        check(len(cuts) == 10, "Unexpected row count")
        found = []
        for i, cut in enumerate(cuts):
            end = cuts[i + 1].start() if i + 1 < len(cuts) else len(source)
            body = source[cut.start():end]
            p = re.findall(r"(\d+)\s+(\d+\.\d+)%", body)
            check(len(p) == 1, "Exact publisher count/rate cell missing")
            n, pct = p[0]
            tag = cut[0]
            found.append(":".join([tag, n, pct]))
            data[tag] = {"year": 2024, "table": level, "pdf_page": page, "publisher_row": i + 1,
                         "published_count": int(n), "published_percent_literal": pct,
                         "cfr_printed": citation_cell(body, tag)}
        check(" ".join(found) == cells, "Publisher extraction and rendered transcription disagree")
    return data

def locate(data, year, table, tag):
    if year != 2024:
        return {"status": "unsupported_edition"}
    if table not in TABLES:
        return {"status": "unrecognized_table_scope"}
    if not isinstance(tag, str) or not re.fullmatch(r"D[0-9]{4}", tag):
        return {"status": "invalid_exact_tag"}
    row = data.get(tag)
    if not row:
        return {"status": "not_in_this_top_ten_publication"}
    if row["table"] != table:
        return {"status": "wrong_table_scope"}
    return dict(row, status="historical_national_context_only", pdf_sha256=PDF_SHA)

def complete(known):
    ranges = {}
    for table in TABLES:
        intervals = []
        rows = [row for row in known.values() if row["table"] == table]
        for row in rows:
            p = row["published_percent_literal"]
            places = len(p.partition(".")[2])
            pct = Fraction(p)
            half = Fraction(1, 2 * 10**places)
            total = 100 * row["published_count"]
            # Permit either tie at interval endpoints, so separation needs no tie-breaking assumption.
            lo, hi = Fraction(total, 1)/(pct+half), Fraction(total, 1)/(pct-half)
            intervals.append((-(-lo.numerator // lo.denominator), hi.numerator // hi.denominator))
        lo, hi = max(x[0] for x in intervals), min(x[1] for x in intervals)
        check(lo <= hi, "No common within-page rounding denominator")
        exhaustive = []
        for n in range(15_000, 18_001):
            if all(abs(Fraction(100*x["published_count"], n) -
                       Fraction(x["published_percent_literal"])) <=
                       Fraction(1, 2*10**len(x["published_percent_literal"].split(".")[1]))
                   for x in rows):
                exhaustive.append(n)
        check(exhaustive == list(range(lo, hi+1)), "Rounding interval failed independent enumeration")
        ranges[table] = [lo, hi]
    check(ranges["standard"][1] < ranges["condition"][0], "Source rounding intervals overlap")
    return ranges

def replay(known, qcor):
    raw = (qcor / "manifest.json").read_bytes()
    check(digest(raw) == MANIFEST_SHA, "Unrecognized QCOR edition")
    manifest = json.loads(raw)
    cols = ["source_ordinal", "reported_clia_id", "survey_event", "survey_date", "deficiency_tag",
            "row_kind", "reported_state", "state_status", "association_state", "registry_candidate_ordinal"]
    check(manifest["source"]["fields"] == cols, "Unexpected admitted field order")
    all_rows = 0
    exact = set()
    dt = Counter()
    counts = Counter()
    labs, visits, state_labs = defaultdict(set), defaultdict(set), defaultdict(set)
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE obs(tag TEXT, lab TEXT, state TEXT, entry INTEGER, event TEXT, date TEXT)")
    for state, shard in manifest["shards"].items():
        raw = (qcor/"shards"/(state+".json")).read_bytes()
        check(digest(raw) == shard["sha256"] and len(raw) == shard["bytes"], "Shard bytes mismatch")
        content = json.loads(raw)
        check(content["state"] == state and content["source_sha256"] == manifest["source"]["source_sha256"]
              and len(content["rows"]) == shard["rows"], "Shard identity mismatch")
        for ordinal, lab, event, date, tag, kind, st, *_ in content["rows"]:
            check(ordinal not in exact and st == state, "Unexpected duplicate ordinal or state")
            exact.add(ordinal)
            all_rows += 1
            if not (isinstance(date,str) and date.startswith("2024-")):
                continue
            check(Date.fromisoformat(date).isoformat() == date, "Unexpected 2024 survey date")
            dt[kind] += 1
            if kind != "nonmemo_tag" or tag not in known:
                continue
            counts[tag] += 1
            labs[tag].add(lab)
            visits[tag].add((lab,event,date,st))
            state_labs[tag].add((st,lab))
            db.execute("INSERT INTO obs VALUES (?,?,?,?,?,?)", (tag,lab,st,ordinal,event,date))
    check(all_rows == manifest["summary"]["source_observations"], "Incomplete national replay")
    db_counts = dict((tag,(obs,laboratories)) for tag,obs,laboratories in db.execute(
        "SELECT tag,COUNT(*),COUNT(DISTINCT lab) FROM obs GROUP BY tag"))
    check(all(db_counts.get(k,(0,0)) == (counts[k],len(labs[k])) for k in known), "QC proof mismatch")
    dt_out = {tag: {"qcor_findings": counts[tag], "qcor_reported_lab_ids": len(labs[tag]),
                    "qcor_state_lab_pairs": len(state_labs[tag]), "qcor_event_groups": len(visits[tag])}
              for tag in known}
    return {"checked_states": len(manifest["shards"]), "checked_rows": all_rows, "rows_dated_2024": dt,
            "qcor_2024_by_tag": dt_out,
            "tags_with_nonmatching_national_laboratory_counts":
             sum(v["qcor_reported_lab_ids"] != known[k]["published_count"] for k,v in dt_out.items())}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    p.add_argument("qcor_public_pack", type=Path)
    a=p.parse_args()
    rows=publication(a.pdf)
    results=replay(rows,a.qcor_public_pack)
    controls=[(2024,"standard","D5413","historical_national_context_only"),
              (2024,"condition","D6033","historical_national_context_only"),
              (2024,"standard","D5400","wrong_table_scope"),
              (2024,"condition","D5401","wrong_table_scope"),
              (2024,"condition","D0000","not_in_this_top_ten_publication"),
              (2024,"condition","D5555","not_in_this_top_ten_publication"),
              (2026,"standard","D5413","unsupported_edition"),
              (2024,"mixed","D5413","unrecognized_table_scope"),
              (2024,"standard","5413","invalid_exact_tag")]
    for y,s,t,expect in controls:
        check(locate(rows,y,s,t)["status"]==expect, "Exact join scope/edition guard failed")
    collision = " " * 69 + "493.1423\n" + " " * 24 + "493.1421  182 1.08%\n"
    check(citation_cell(collision, "D6063") == "493.1421", "Narrative reference displaced citation")
    for invalid in (" " * 69 + "493.1423", " " * 24 + "493.1423",
                    collision + " " * 24 + "493.1421"):
        try:
            citation_cell(invalid, "D6063")
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid citation cell passed")
    print(json.dumps({"citation_cell_controls": 4, "source_context_only": True, "admitted": False, "exact_table": rows,
                      "denominator_intervals_if_rounded": complete(rows),
                      "lookup_controls": len(controls), **results},sort_keys=True,indent=2))

if __name__ == "__main__":
    main()
