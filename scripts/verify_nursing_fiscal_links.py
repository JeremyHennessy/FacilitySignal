"""Check both published citation families against fiscal dates and an owner-supplied ZIP.

Compare repeated observations as multisets. The receipt contains counts and hashes only.
The contract personnel entry is checked for presence and never multiplied by citation count.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
from datetime import date
from io import BytesIO, TextIOWrapper
import json
from pathlib import Path
from zipfile import ZipFile

from build_combined import require, sha
from scripts import verify_nursing_original_indicator_candidate as pins
from scripts import qualify_nursing_operations as ops
from scripts import snf_public_admission as snf

PERIODS = "fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f"


def verify(archive, runtime):
    require(sha(archive) == pins.ARCHIVE_PIN, "October archive")
    def read(path, digest):
        raw = (runtime/path).read_bytes()
        require(pins.digest(raw) == digest, "runtime source")
        return json.loads(raw)

    amount = read(snf.PATH, snf.delivery.SHA)
    reports = read("web/hcris-capacity/snf.json", PERIODS)
    fields = ("report_key", "ccn", "state", "period_begin", "period_end")
    index = {r["report_key"]:r for r in amount["records"]}
    require(len(index) == len(amount["records"]) == len(reports["records"]) == 13408, "report count")
    windows = defaultdict(list)
    for r in reports["records"]:
        old = index[r["report_key"]]
        require(all(r[k] == old[k] for k in fields), "fiscal identity")
        windows[r["state"], r["ccn"]].append((r["period_begin"], r["period_end"], r["report_key"]))
    for periods in windows.values():
        periods.sort()
        require(all(a<=b for a,b,_ in periods) and all(a[1]<b[0] for a,b in zip(periods,periods[1:])),
                "ambiguous window")
    require(len(windows)==12894, "facility count")

    def report(key, day):
        return next((k for a,b,k in windows.get(key,()) if a<=day<=b), None)

    source, actual = defaultdict(Counter), defaultdict(Counter)
    counts = Counter()
    with ZipFile(archive) as z:
        for family, (name,digest,rows) in pins.MEMBERS.items():
            require(z.namelist().count(name)==1, "unique October member")
            raw = z.read(name)
            require(pins.digest(raw)==digest, "citation file")
            reader = csv.DictReader(TextIOWrapper(BytesIO(raw),encoding="utf-8-sig", newline=""), strict=True)
            for i,row in enumerate(reader,1):
                key = row["State"], row["CMS Certification Number (CCN)"]
                day = date.fromisoformat(row["Survey Date"]).isoformat()
                k = report(key, day)
                if k is None:
                    continue
                tag = row["Deficiency Prefix"]+row["Deficiency Tag Number"]
                source[k][family,day,tag,row["Scope Severity Code"]] += 1
                counts[family] += 1
                counts["infrastructure_subset"] += int(tag in ops.TAGS)
                counts["missing_amount" if index[k]["contract_labor_usd"] is None else "reported_amount"] += 1
            require(i==rows, "source population")
    root = Path("web/cms-nursing-regulatory")
    manifest = read(root/"manifest.json",pins.BASE_PIN)
    held = Counter()
    for bucket,pin in manifest["shards"].items():
        payload = read(root/"shards"/(bucket+".json"),pin["sha256"])
        require(payload["bucket"]==bucket, "bucket")
        for ccn,record in payload["records"].items():
            for family in pins.MEMBERS:
                held[family] += len(record[family])
                for row in record[family]:
                    k = report((bucket[:2],ccn),row[0])
                    if k is not None:
                        actual[k][family,row[0],row[2],row[5]] += 1
    require(held=={k:v[2] for k,v in pins.MEMBERS.items()} and source==actual,"original citation cross-check")
    providers = len({(index[k]["ccn"], index[k]["state"]) for k in source})
    require((len(source), providers, max(sum(v.values()) for v in source.values()))==(11222,11021,120),
            "matched periods")
    require(counts==dict(health_citations=108479,fire_citations=46480,infrastructure_subset=14526,
                         missing_amount=35336,reported_amount=119623),"dated coverage")
    return dict(status="PASS", archive=pins.ARCHIVE_PIN, capacity=PERIODS, public_pack=pins.BASE_PIN,
                financial=snf.delivery.SHA, rows=counts, population=held, reports=len(source),
                provider_records=providers, newly_admitted_fields=0, azure_writes=0, raw_exports=0)


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("archive",type=Path)
    p.add_argument("runtime",type=Path)
    args = p.parse_args()
    print(json.dumps(verify(args.archive,args.runtime),sort_keys=True))
