#!/usr/bin/env python3
"""Read-only bridge check: no new source admission, no provider/property linkage."""
import argparse, collections, hashlib, json, pathlib
PINS={
 "cms-public-certification-notices/manifest.json":"ba5a4841dd413564b90a82e3d41377dd16b889e58a75dfcb7430803a47ee5b9a",
 "cms-qcor-clia/manifest.json":"805a4ef4baaadb6c48335a22717ba8a5813ed4d6d30e41f9ae59a4d8ab8b3cfb",
 "cms-certification/manifest.json":"08f95d8bd09de10ec3ddadae458892e91ffa4c5952e40ad68f0aa780c851cb6d",
}
a=argparse.ArgumentParser();a.add_argument("web",type=pathlib.Path); args=a.parse_args()
def exact(path,sha):
 b=(args.web/path).read_bytes()
 assert hashlib.sha256(b).hexdigest()==sha,path
 return json.loads(b)
n,s,r=(exact(p,h) for p,h in PINS.items())
assert n["source"]["certification_manifest_sha256"]==s["source"]["certification_manifest_sha256"]==PINS["cms-certification/manifest.json"]
registry_edition=r["sources"]["clia"]["source_sha256"]
assert s["source"]["registry_source_sha256"]==registry_edition
assert r["sources"]["clia"]["period"]==n["source"]["certification_period"]==s["source"]["certification_period"]
notice_shard=n["shards"]["notices"]
notices=exact("cms-public-certification-notices/shards/notices.json",notice_shard["sha256"])
assert len(notices["rows"])==notice_shard["rows"]==382
assert notices["source_sha256"]==n["source"]["source_sha256"]
survey=collections.defaultdict(list)
for state,shard in s["shards"].items():
 data=exact(f"cms-qcor-clia/shards/{state}.json",shard["sha256"])
 assert data["state"]==state and data["source_sha256"]==s["source"]["source_sha256"]
 assert len(data["rows"])==shard["rows"]
 for row in data["rows"]:
  if row[7]=="qualified_postal_code":
   assert row[6]==state
   survey[(row[6],row[1],row[2],row[3])].append(row)
def candidate_key(reg,key,item,notice):
 pointer=notice[7]
 return (notice[6]=="clia_registry_candidate" and notice[8] is None and
  bool(pointer) and pointer==[reg,item["record"][0],key,item["record"][1]] and
  notice[3]==item["record"][1] and reg=="clia" and not item["directory_candidates"])
notice_groups=collections.defaultdict(list); unresolved=[]; shards={}; counters=collections.Counter();case_map={}
for row in notices["rows"]:
 if row[6]!="clia_registry_candidate": continue
 reg,ordinal,key,state=row[7]
 bucket="clia-"+str(sum(map(ord,key))%128).zfill(3)
 if bucket not in shards:
  pin=r["shards"][bucket]
  pack=exact(f"cms-certification/shards/{bucket}.json",pin["sha256"])
  assert pack["registry"]=="clia" and pack["bucket"]==bucket and pack["source_sha256"]==registry_edition
  assert len(pack["records"])==pin["records"]
  shards[bucket]=pack["records"]
 item=shards[bucket].get(key)
 if not item or not candidate_key(reg,key,item,row):
  unresolved.append(row[0]);continue
 notice_groups[(state,key,ordinal)].append(row)
 for j,wrong in [(0,"qies"),(1,ordinal+1),(2,key+"9"),(3,"ZZ")]:
  changed=list(row);changed[7]=list(row[7]);changed[7][j]=wrong
  assert not candidate_key(reg,key,item,changed)
  counters["wrong_pointer_controls"]+=1
 for j,wrong in [(3,"ZZ"),(6,"registry_and_directory_candidate"),(8,["hospital",state,key])]:
  changed=list(row);changed[j]=wrong
  assert not candidate_key(reg,key,item,changed)
  counters["wrong_pointer_controls"]+=1
for (state,key,event,date),group in survey.items():
 if not all(x[8]=="clia_registry_candidate" and isinstance(x[9],int) and x[9]>0 and x[9]==group[0][9] for x in group): continue
 counters["exact_survey_groups"]+=1
 if (state,key,group[0][9]) not in notice_groups: continue
 hits=notice_groups[state,key,group[0][9]]
 counters["exact_intersection_groups"]+=1;counters["underlying_survey_rows"]+=len(group)
 case_map[(state,key,group[0][9])]=[h[0] for h in hits]
 if "example" not in counters:
  example={"state":state,"key":key,"event":event,"date":date,"registry_ordinal":group[0][9],"survey_rows":len(group),"notice_rows":[h[0] for h in hits]}
  counters["example"]=1
counters.pop("example",None)
print(json.dumps({"pinned_manifests":PINS,"survey_shards":len(s["shards"]),"registry_shards_checked":len(shards),"clia_registry_notice_candidates":sum(len(v) for v in notice_groups.values())+len(unresolved),"unresolved_notices":unresolved,"verified_registry_keys":len(notice_groups),"cross_source_keys":len(case_map),"cross_source_notice_rows":len({n for v in case_map.values() for n in v}),"checks":dict(counters),"example":locals().get("example")},indent=2))
