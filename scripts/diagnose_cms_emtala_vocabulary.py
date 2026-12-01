"""R02: aggregate-only diagnosis of the pinned EMTALA vocabulary failure.

Does not alter the failed candidate, retain workbook rows, or publish a new pack.
Only fixed field labels and aggregate counts are emitted.
"""
import argparse
from collections import Counter
from pathlib import Path
import re
import tempfile
import openpyxl
from scripts import build_cms_emtala_regulatory as source

FIELDS = {
    "survey_type": (9, 150, 3, False),
    "deficiency_tag": (10, 40, 4, True),
    "tag_type": (12, 100, 6, False),
    "hospital_subtype": (2, 100, 8, False),
}


def diagnose(rows, vocab, expected):
    counts = {name: Counter() for name in FIELDS}
    failures = Counter()
    total = 0
    for values in rows:
        if not any(v is not None and v != "" for v in values):
            continue
        total += 1
        source.require(total <= expected and len(values) == len(source.HEADER), "source row shape")
        bad = []
        for name, (idx, limit, vid, upper) in FIELDS.items():
            try:
                v = source.text_field(values[idx], limit)
                if upper:
                    v = v.upper()
            except ValueError:
                counts[name]["invalid"] += 1
                bad.append(name)
                continue
            if v in vocab[vid]:
                counts[name]["known_blank" if not v else "known_nonblank"] += 1
            else:
                counts[name]["unknown_blank" if not v else "unknown_nonblank"] += 1
                bad.append(name)
            if name == "deficiency_tag":
                counts[name]["tag_grammar_match" if re.fullmatch(r"[A-Z0-9]{1,5}", v) else "tag_grammar_other"] += 1
        failures["+".join(bad) if bad else "all_four_known"] += 1
    source.require(total == expected, "source row count")
    source.require(sum(failures.values()) == total, "joint failure reconciliation")
    for c in counts.values():
        source.require(sum(c[k] for k in ("known_blank", "known_nonblank", "unknown_blank", "unknown_nonblank", "invalid")) == total, "field reconciliation")
    return {"source_rows": total, "field_membership": {k: dict(v) for k, v in counts.items()},
            "joint_vocab_failure_counts": dict(failures), "rows_published": 0, "raw_values_retained": 0,
            "publication_qualification": False}


def inspect(path, vocab):
    source.require(source.digest(path.read_bytes()) == source.SOURCE_SHA, "publisher workbook digest changed")
    book = openpyxl.load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        source.require(book.sheetnames == [source.SHEET], "source worksheet")
        sheet = book[source.SHEET]
        sheet.reset_dimensions()
        it = sheet.iter_rows(values_only=True)
        source.require(tuple(next(it, ())) == source.HEADER, "exact source header")
        return diagnose(it, vocab, source.EXPECTED_ROWS)
    finally:
        book.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt", type=Path, required=True)
    a = p.parse_args()
    try:
        source.require(not a.receipt.exists(), "new receipt")
        known = source.known_hospital()
        source.probe.URL = source.URL
        with tempfile.TemporaryDirectory(prefix="emtala-vocabulary-diagnostic-") as td:
            path = Path(td) / "emtala.xlsx"
            meta = source.probe.download(path)
            source.require(meta["sha256"] == source.SOURCE_SHA, "publisher workbook digest changed")
            result = inspect(path, known[1])
        result.update({"status": "DIAGNOSTIC_ONLY", "source_sha256": source.SOURCE_SHA, "publisher_downloads": 1,
                       "reference_manifest_sha256": "abf49ff108e06e7444fe8184d7137586866ee6e8f75e9a91a8f418a8cdfb149d",
                       "failed_candidate_run": 46730596183, "public_app_deployed": False, "azure_writes": 0})
        with a.receipt.open("xb") as out:
            out.write(source.encode(result))
        print("EMTALA_VOCABULARY_DIAGNOSTIC", source.encode(result).decode(), flush=True)
    except Exception:
        p.exit(1, "EMTALA diagnostic stopped; no source values or candidate published.\n")


if __name__ == "__main__":
    main()
