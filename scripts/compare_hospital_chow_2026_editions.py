"""Offline edition history for the pinned 2026 CMS Hospital CHOW main files.

Never treats an edition row, key disappearance or change as a new transaction,
legal correction, current owner, or facility linkage. Outputs aggregate only.
"""
import argparse
import collections
import io
import json
import re
import zipfile
from pathlib import Path

from qualify_hospital_chow_q3_2026 import HEADER, PIN, TYPES, effective_date, need, parse_csv, sha

ARCHIVE = "a056e1894a82861bde8c76a6337d0b39105c431caecbc53572eaeb437517bf87"
PREFIX = "Hospital Change of Ownership/"
PINS = {
    "2026-Q1": ("Hospital_CHOW_2026.04.01.csv", "1a12c3d52c5bf7555fe23190da00cc85a769a3c758a35f4b16056f0f6427f6b7", 245191, 755),
    "2026-Q2": ("Hospital_CHOW_2026.07.17.csv", "f23bf19be0a37850cf1f9ff8d002d8845bbf9802c054be5d738087547d828002", 250997, 772),
    "2026-Q3": ("Hospital_CHOW_2026.09.29.csv", PIN, 253613, 779),
}
KEY = tuple(HEADER.index(x) for x in (
    "ENROLLMENT ID - BUYER", "ENROLLMENT ID - SELLER", "CHOW TYPE CODE", "EFFECTIVE DATE"))
DATE_I, TYPE_I = HEADER.index("EFFECTIVE DATE"), HEADER.index("CHOW TYPE CODE")
TYPE_TEXT_I = HEADER.index("CHOW TYPE TEXT")


def indexed(records):
    """Retain a source-positioned tuple per provisional analytical key."""
    result = collections.defaultdict(list)
    for position, row in records:
        k = tuple(row[i] for i in KEY)
        need(all(re.fullmatch(r"[A-Z0-9]{15}", v) for v in k[:2]), "unsupported party key")
        need(effective_date(k[3]), "unsupported effective-date literal")
        need(TYPES.get(k[2]) == row[TYPE_TEXT_I], "inconsistent source type")
        result[k].append((position, row))
    return dict(result)


def compare(old, new):
    common = old.keys() & new.keys()
    removed, added = old.keys() - new.keys(), new.keys() - old.keys()
    changed = collections.Counter()
    exact = variants = ambiguous = 0
    for k in common:
        if len(old[k]) != 1 or len(new[k]) != 1:
            ambiguous += 1
        elif old[k][0][1] == new[k][0][1]:
            exact += 1
        else:
            variants += 1
            changed.update(f for f, x, y in zip(HEADER, old[k][0][1], new[k][0][1]) if x != y)
    need(exact + variants + ambiguous == len(common), "common key count mismatch")
    need(len(common) + len(removed) == len(old) and len(common) + len(added) == len(new),
         "edition key population mismatch")
    # An unordered same-party collision is neither a revision nor continuity.
    # Use the exact ordered buyer/seller pair, but only as a warning count.
    return {
        "shared_identical_unique_keys": exact,
        "shared_changed_unique_keys": variants,
        "shared_ambiguous_keys": ambiguous,
        "prior_only_provisional_keys": len(removed),
        "later_only_provisional_keys": len(added),
        "later_only_unique_keys": sum(len(new[k]) == 1 for k in added),
        "same_ordered_pair_across_prior_only_and_later_only": len(
            {k[:2] for k in removed} & {k[:2] for k in added}),
        "changed_fields_among_unique_shared_keys": dict(sorted(changed.items())),
        "later_only_keys_by_effective_year": dict(sorted(collections.Counter(
            str(effective_date(k[3]).year) for k in added).items())),
    }


def classify_presence(editions):
    return dict(sorted(collections.Counter(
        "".join("1" if k in edition else "0" for edition in editions)
        for k in set().union(*(edition.keys() for edition in editions))).items()))


def audit(download):
    need(sha(download) == ARCHIVE, "unreviewed CMS archive bytes")
    names = {PREFIX + q + "/" + v[0] for q, v in PINS.items()}
    folders = {PREFIX, *(PREFIX + q + "/" for q in PINS)}
    records, meta = {}, {}
    with zipfile.ZipFile(io.BytesIO(download)) as archive:
        infos = archive.infolist()
        need(len(infos) == len(names | folders)
             and {i.filename for i in infos} == names | folders
             and all(i.is_dir() == (i.filename in folders) for i in infos),
             "unexpected archive layout")
        for quarter, (name, digest, size, count) in PINS.items():
            path = PREFIX + quarter + "/" + name
            need(archive.getinfo(path).file_size == size, "unexpected source member size")
            data = archive.read(path)
            need(set(data) - set(range(128)) == {191}, "changed high-byte contract")
            rows = list(parse_csv(data, digest))
            need(len(rows) == count, "unexpected source row count")
            keys = indexed(rows)
            records[quarter] = keys
            dates = [effective_date(r[DATE_I]) for _,r in rows]
            meta[quarter] = {"member": path, "sha256": digest, "bytes": size,
                "rows": count, "provisional_keys": len(keys),
                "ambiguous_provisional_keys": sum(len(v)>1 for v in keys.values()),
                "raw_duplicate_rows": count-len({r for _,r in rows}),
                "first_effective_date": min(dates).isoformat(),
                "last_effective_date": max(dates).isoformat(),
                "source_types": dict(sorted(collections.Counter(r[TYPE_I] for _,r in rows).items()))}
    deltas = {f"{a} to {b}": compare(records[a], records[b])
              for a,b in (("2026-Q1","2026-Q2"),("2026-Q2","2026-Q3"),("2026-Q1","2026-Q3"))}
    # The only comparison exposed is an aggregate; no provisional keys, row
    # values, row location lists, owner files or association records are emitted.
    return {"status": "publisher_edition_history_validated_no_admission", "archive_sha256": ARCHIVE,
            "archive_bytes": len(download), "edition_files": meta,
            "key_presence_by_q1_q2_q3": classify_presence(tuple(records.values())),
            "comparisons": deltas, "simple_append_rows": sum(v["rows"] for v in meta.values()),
            "distinct_provisional_keys_across_editions": len(set().union(*(x.keys() for x in records.values()))),
            "public_admitted": False, "native_deployed": False, "azure_write": False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("publisher_zip", type=Path)
    arg = p.parse_args()
    print(json.dumps(audit(arg.publisher_zip.read_bytes()), indent=2, sort_keys=True, ensure_ascii=True))


if __name__ == "__main__":
    main()
