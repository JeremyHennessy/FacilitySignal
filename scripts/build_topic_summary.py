"""Rebuild the public topic index from the exact restored Pages directory."""
import collections, hashlib, json, re, sys
from pathlib import Path

root = Path(sys.argv[1])
app = Path("product/product.js")
js = app.read_text()
pin = re.search(r'const nursingRegulatoryPin="(\w+)"', js)[1]
topics = {name: json.loads(tags) for name, tags in re.findall(
    r'^ (\w+):\["[^"]+",\s*(\[.*?\])\]', "\n".join(
        js.split("const "+group+"={")[1].split("};")[0] for group in ("clinicalTopics", "systemTopics")), re.M)}
assert len(topics) == 18
codes = {code: k for k, tags in topics.items() for code in tags}
assert len(codes) == sum(map(len,topics.values()))

def read(path, sha):
    data = (root/path).read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(path)
    return json.loads(data)

manifest = read("cms-nursing-regulatory/manifest.json", pin)
directory = read("public-directory/nursing.json", manifest["directory_sha256"])
expected = {(r["state"], r["ccn"]) for r in directory["records"]}
seen = set()
totals = collections.Counter()
index = {k: {} for k in topics}
for bucket, meta in sorted(manifest["shards"].items()):
    data = read("cms-nursing-regulatory/shards/"+bucket+".json", meta["sha256"])
    state = bucket.split("-")[0]
    assert data["bucket"] == bucket
    for ccn, records in data["records"].items():
        assert (state,ccn) not in seen
        seen.add((state,ccn))
        dates = collections.defaultdict(list)
        for family in ("health_citations","fire_citations"):
            totals[family] += len(records[family])
            for row in records[family]:
                code = row[2]
                if code == "F0880":
                    assert row[3:5] == ["Infection Control Deficiencies", "Provide and implement an infection prevention and control program."]
                if code in codes:
                    assert (family == "health_citations") == code.startswith("F")
                    dates[codes[code]].append(row[0])
        for topic, values in dates.items():
            a = index[topic].setdefault(state,[0,0,"9999",""])
            a[0] += len(values)
            a[1] += 1
            a[2] = min(a[2],min(values))
            a[3] = max(a[3],max(values))
assert seen == expected and len(seen) == 14686
assert totals == {"health_citations":418682,"fire_citations":200387}
payload = json.dumps(dict(pin=pin,topics=topics,states=index),separators=(",",":"))
print({k:sum(r[0] for r in states.values()) for k,states in index.items()})
line = "const nationalTopics="+payload+";"
if "--write" in sys.argv:
    app.write_text(re.sub("^const nationalTopics=.*;$",line,js,flags=re.M))
elif line not in js.splitlines():
    raise ValueError("Stale national topic index")
