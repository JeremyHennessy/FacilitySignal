#!/usr/bin/env python3
"""Qualification only: crosswalk exact 2024 benchmark tags to one dated CMS manual."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

MANUAL_SHA = "fe02155c4d0a9243c66a59f0ae347e9ab5ecee9af3fb1d42a7a76cbf4abeaaa4"
BENCHMARK_PDF_SHA = "14b9659801a071b4e65a6d70baf4419d05506d34d663113a369fe8ca46ae191e"
URL = "https://www.cms.gov/files/document/qso-25-10-clia-revised-2025-06-23.pdf"
TAG = re.compile(r"D[0-9]{4}\Z")
CFR = re.compile(r"(493\.[0-9]+)((?:\([a-zA-Z0-9]+\))*)\Z")
HEADING = re.compile(r"^§\s*(493\.[0-9]+)\s+(Standard|Condition):")
PARA = re.compile(r"^((?:\([A-Za-z0-9]+\))+)(?=[\s.,:;]|$)")
EXACT_PAGES = dict(zip(
    "D2000 D2016 D5209 D5217 D5300 D5400 D5401 D5403 D5413 D5417 D5421 D5429 D5805 D6000 D6016 D6033 D6063 D6076 D6108 D6168".split(),
    [60,69,129,132,137,148,148,149,153,155,157,167,276,293,301,305,315,321,332,358],
))

def require(condition, message):
    if not condition:
        raise ValueError(message)

def crosswalk(layout, benchmark):
    rows = benchmark["exact_table"]
    require(benchmark["publisher_pdf_sha256"] == BENCHMARK_PDF_SHA and
            benchmark["admitted"] is False and set(rows) == set(EXACT_PAGES), "Unexpected benchmark")
    pages = layout.split("\f")
    lines = [(page, line.strip()) for page, text in enumerate(pages, 1)
             for line in text.splitlines() if line.strip()]
    tagged = [(idx, text) for idx, (_, text) in enumerate(lines) if TAG.fullmatch(text)]
    blocks = {}
    for k, (begin, tag) in enumerate(tagged):
        if tag not in rows:
            continue
        require(tag not in blocks, f"Ambiguous exact manual tag: {tag}")
        end = tagged[k+1][0] if k+1 < len(tagged) else len(lines)
        blocks[tag] = lines[begin:end]
    result = {}
    for tag, row in sorted(rows.items()):
        require(tag in blocks and row["year"] == 2024, f"Missing scoped manual tag: {tag}")
        block = blocks[tag]
        require(block[0][0] == EXACT_PAGES[tag], f"Wrong manual page: {tag}")
        heading = next((HEADING.match(text) for _, text in block if HEADING.match(text)), None)
        expected = CFR.fullmatch(row["cfr_printed"])
        require(expected is not None and heading is not None and
                heading[1] == expected[1] and heading[2].lower() == row["table"],
                f"Wrong manual heading or level: {tag}")
        paragraph = expected[2]
        paragraph_page = None
        if paragraph:
            first = next(((page, match[1]) for page, line in block
                          if (match := PARA.match(line))), None)
            require(first is not None and first[1] == paragraph,
                    f"Wrong exact paragraph heading: {tag}")
            paragraph_page = first[0]
        result[tag] = {"benchmark_year": 2024, "table": row["table"],
                       "benchmark_citation": expected[0], "manual_tag_page": block[0][0],
                       "manual_paragraph_page": paragraph_page,
                       "dated_manual_page_url": f"{URL}#page={paragraph_page or block[0][0]}",
                       "authority_scope": "2025 interpretive reference only; not the survey-date rule"}
    return result

def controls(layout, benchmark, expected):
    require(expected["D5417"]["manual_tag_page"] == 155 and
            expected["D5417"]["manual_paragraph_page"] == 156, "Lost cross-page exact paragraph")
    for tag,field,wrong in [
        ("D6063","cfr_printed","493.1423"), ("D6016","cfr_printed","493.1407(c)"),
        ("D5417","cfr_printed","493.1252(b)"), ("D2000","table","standard"),
        ("D2000","year",2025)]:
        bad = json.loads(json.dumps(benchmark))
        bad["exact_table"][tag][field] = wrong
        try:
            crosswalk(layout, bad)
        except ValueError:
            continue
        raise AssertionError(f"Incorrect {tag} {field} accepted")
    try:
        crosswalk(layout + "\nD6063\n", benchmark)
    except ValueError:
        return 7
    raise AssertionError("Duplicate tag accepted")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dated_appendix", type=Path)
    p.add_argument("corrected_benchmark", type=Path)
    args = p.parse_args()
    require(hashlib.sha256(args.dated_appendix.read_bytes()).hexdigest() == MANUAL_SHA,
            "Unrecognized dated manual edition")
    benchmark = json.loads(args.corrected_benchmark.read_bytes())
    layout = subprocess.check_output(["pdftotext", "-layout", args.dated_appendix, "-"]).decode()
    result = crosswalk(layout, benchmark)
    print(json.dumps({"admitted": False, "manual_edition": "2025-06-23",
          "manual_url": URL, "manual_sha256": MANUAL_SHA, "benchmark_pdf_sha256": BENCHMARK_PDF_SHA,
          "exact_tags": len(result), "exact_paragraphs": sum(bool(r["manual_paragraph_page"]) for r in result.values()),
          "controls": controls(layout, benchmark, result), "references": result}, sort_keys=True, indent=2))

if __name__ == "__main__":
    main()
