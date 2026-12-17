"""Verify exact national issue counts against a sealed restored Pages tar.
Usage: python SCRIPT.py PAGES_TAR EXACT_CANDIDATE_PRODUCT_JS
"""
import collections, datetime, hashlib, json, re, sys, tarfile

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

source=open(sys.argv[2],encoding="utf-8").read()
match=re.search(r"(?m)^const nationalTopics=(\{[^\n]*\});$",source)
assert match,"No exact candidate topic literal"
candidate=json.loads(match.group(1))
by_tag=collections.defaultdict(set)
for topic,tags in candidate["topics"].items():
    assert len(tags)==len(set(tags)), topic
    for tag in tags:
        by_tag[tag].add(topic)
scopes=collections.defaultdict(lambda:[0,set(),None,None])
counts=collections.Counter()
seen=set()
with tarfile.open(sys.argv[1]) as archive:
    def read(name):
        return archive.extractfile("./web/"+name).read()
    raw_dir=read("public-directory/nursing.json")
    raw_manifest=read("cms-nursing-regulatory/manifest.json")
    assert sha(raw_manifest)==candidate["pin"]
    m=json.loads(raw_manifest)
    assert sha(raw_dir)==m["directory_sha256"]
    rows=json.loads(raw_dir)["records"]
    directory={(x["state"],x["ccn"]) for x in rows}
    assert len(directory)==len(rows)==m["provider_records"]
    for key,meta in m["shards"].items():
        raw=read("cms-nursing-regulatory/shards/"+key+".json")
        assert sha(raw)==meta["sha256"] and len(raw)==meta["bytes"],key
        shard=json.loads(raw)
        assert shard["bucket"]==key and shard["release"]==m["release"]
        assert len(shard["records"])==meta["providers"]
        state=key.rsplit("-",1)[0]
        for ccn,groups in shard["records"].items():
            k=(state,ccn)
            assert k in directory and k not in seen,k
            seen.add(k)
            for family in ("fire_citations","health_citations"):
                counts[family]+=len(groups[family])
                for row in groups[family]:
                    dt,_,tag,*_=row
                    if tag not in by_tag:
                        continue
                    assert (tag.startswith("F"))==(family=="health_citations"),(state,ccn,tag,family)
                    assert datetime.date.fromisoformat(dt).isoformat()==dt
                    for topic in by_tag[tag]:
                        entry=scopes[topic,state]
                        entry[0]+=1
                        entry[1].add(ccn)
                        entry[2]=min(dt,entry[2] or dt)
                        entry[3]=max(dt,entry[3] or dt)
    assert seen==directory
    actual={topic:{} for topic in candidate["topics"]}
    for (topic,state),(count,providers,start,end) in scopes.items():
        actual[topic][state]=[count,len(providers),start,end]
    expected=candidate["states"]
    errors=[(topic,state,expected[topic].get(state),actual[topic].get(state))
           for topic in expected for state in sorted(expected[topic].keys()|actual[topic].keys())
           if expected[topic].get(state)!=actual[topic].get(state)]
    assert not errors, errors[:20]
    print(json.dumps({"shards":len(m["shards"]),"providers":len(seen),"source_rows":counts,
      "topics":len(actual),"nonzero_scopes":len(scopes),"overlapping_tags":{k:sorted(v) for k,v in by_tag.items() if len(v)>1},
      "rows_by_topic":{k:sum(i[0] for i in v.values()) for k,v in actual.items()}},sort_keys=True))
