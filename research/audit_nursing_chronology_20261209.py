"""Independent literal date-axis audit of the pinned public runtime (no writes to data)."""
import collections, datetime, hashlib, json, sys, tarfile

AXES = (
    ("survey_dates","survey_date"), ("health_citations","survey_date"),
    ("fire_citations","survey_date"), ("survey_summary","health_survey_date"),
    ("survey_summary","fire_survey_date"), ("penalties","penalty_date"),
    ("health_citations","reported_correction_date"), ("fire_citations","reported_correction_date"),
    ("penalties","reported_payment_denial_start"),
)
ORDER = {pair:i for i,pair in enumerate(AXES)}
PREFIX = "./web/cms-nursing-regulatory/"
PIN = "509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948"

def date_of(raw):
    try: parsed = datetime.date.fromisoformat(raw)
    except (ValueError, TypeError): return None
    return parsed if parsed.isoformat() == raw else None

checks, totals = [], collections.Counter()
with tarfile.open(sys.argv[1]) as archive:
    get = lambda p: archive.extractfile(PREFIX+p).read()
    raw = get("manifest.json")
    assert hashlib.sha256(raw).hexdigest() == PIN
    manifest = json.loads(raw)
    for bucket, pin in sorted(manifest["shards"].items()):
        data = get("shards/"+bucket+".json")
        assert len(data)==pin["bytes"] and hashlib.sha256(data).hexdigest()==pin["sha256"]
        shard = json.loads(data)
        assert shard["bucket"]==bucket and shard["release"]==manifest["release"]
        assert len(shard["records"])==pin["providers"]
        assert {s:sum(len(rec[s]) for rec in shard["records"].values()) for s in manifest["sources"]}==pin["rows"]
        totals["shards"] += 1
        for provider, rec in sorted(shard["records"].items()):
            dated, undated = [], []
            for (family,field) in AXES:
                idx = manifest["sources"][family]["fields"].index(field)
                for pos, row in enumerate(rec[family],1):
                    date = date_of(row[idx])
                    (dated if date else undated).append((date,family,field,pos))
                    totals[f"{family}:{field}:"+("dated" if date else "undated")]+=1
            totals["providers"]+=1
            scope = bucket+":"+provider
            if int(hashlib.sha256(scope.encode()).hexdigest()[:8],16)%113!=0 and provider!="335148": continue
            dated.sort(key=lambda r:(-r[0].toordinal(),ORDER[r[1:3]],r[3]))
            checks.append({"records":rec,"expectedDated":[[v[0].isoformat(),*v[1:]] for v in dated],"expectedUndated":undated})
assert totals["shards"]==415
with open(sys.argv[2],"w",encoding="utf-8") as fd: json.dump(checks,fd,separators=(",",":"))
print(json.dumps(dict(totals,checked_provider_fixtures=len(checks)),sort_keys=True))
