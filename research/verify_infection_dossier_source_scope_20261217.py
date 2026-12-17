"""Source replay for exact F0880 and A0750 dossier selections, no browser or promotion."""
import collections, hashlib, json, re, sys, tarfile

def digest(b): return hashlib.sha256(b).hexdigest()

candidate = open(sys.argv[2], encoding="utf-8").read()
topics = json.loads(re.search(r"(?m)^const nationalTopics=(\{[^\n]*\});$",candidate).group(1))
assert topics["topics"]["infection_control"]==["F0880"]
scope=collections.defaultdict(lambda:[0,set(),None,None])
hosp=collections.Counter()
nursing_ids=set(); hospital_ids=set()
focus=collections.defaultdict(list)
qualified_provider=set()
with tarfile.open(sys.argv[1]) as t:
    def read(p): return t.extractfile("./web/"+p).read()
    def directory(kind):
        raw=read("public-directory/"+kind+".json")
        return {(x["state"],x["ccn"]) for x in json.loads(raw)["records"]},digest(raw)
    nurse,nurse_sha=directory("nursing")
    rn=read("cms-nursing-regulatory/manifest.json")
    assert digest(rn)==topics["pin"]
    nm=json.loads(rn)
    assert nm["directory_sha256"]==nurse_sha
    seen=set()
    for shard,pin in nm["shards"].items():
        body=read("cms-nursing-regulatory/shards/"+shard+".json")
        assert digest(body)==pin["sha256"] and len(body)==pin["bytes"]
        st=shard.rsplit("-",1)[0]
        data=json.loads(body)
        assert data["bucket"]==shard
        for ccn,r in data["records"].items():
            assert (st,ccn) in nurse and (st,ccn) not in seen
            seen.add((st,ccn))
            for pos,row in enumerate(r["health_citations"],1):
                if row[2]!="F0880": continue
                ident=(st,ccn,pos)
                assert ident not in nursing_ids
                nursing_ids.add(ident)
                z=scope[st]
                z[0]+=1;z[1].add(ccn)
                z[2]=min(row[0],z[2] or row[0]);z[3]=max(row[0],z[3] or row[0])
                if "nursing" not in focus:focus["nursing"].append([st,ccn,pos,row[0]])
    assert seen==nurse
    exact={k:[c,len(ids),a,b] for k,(c,ids,a,b) in scope.items()}
    assert exact==topics["states"]["infection_control"]
    hraw=read("cms-qcor-hospital/manifest.json")
    assert digest(hraw)=="abf49ff108e06e7444fe8184d7137586866ee6e8f75e9a91a8f418a8cdfb149d"
    hm=json.loads(hraw)
    dirs={}
    for kind,meta in hm["directories"].items():
        keys,sha=directory(kind)
        assert sha==meta["sha256"] and len(keys)==meta["records"]
        dirs[kind]=keys
    total=0
    for shard,pin in hm["shards"].items():
        body=read("cms-qcor-hospital/shards/"+shard+".json")
        assert digest(body)==pin["sha256"] and len(body)==pin["bytes"]
        data=json.loads(body);assert data["bucket"]==shard
        st=shard.rsplit("-",1)[0]
        for ccn,r in data["records"].items():
            candidates=sorted(k for k,rows in dirs.items() if (st,ccn) in rows)
            assert candidates==sorted(r["directory_sources"])
            total+=len(r["rows"])
            for row in r["rows"]:
                if row[4]!="A0750":continue
                ident=(st,ccn,row[0])
                assert ident not in hospital_ids
                hospital_ids.add(ident)
                if row[7]!="tag" or row[6]!="Standard":hosp["other_row_kind_or_type"]+=1;continue
                if row[8]!="Short Term":hosp["other_reported_subtype"]+=1;continue
                if candidates!=["hospital"]:hosp["nonunique_or_other_directory"]+=1;continue
                hosp["qualified_dossier_rows"]+=1
                qualified_provider.add((st,ccn))
                if (st,ccn)==("NY","330204"):focus["hospital"].append([row[0],row[2]])
    assert total==hm["summary"]["rows"]
    assert sum(hosp.values())==len(hospital_ids)
    print(json.dumps({"nursing_shards":len(nm["shards"]),"qcor_shards":len(hm["shards"]),
       "nursing_f0880_rows":len(nursing_ids),"nursing_f0880_states":len(scope),"nursing_f0880_providers":sum(len(x[1]) for x in scope.values()),
       "hospital_a0750_rows":len(hospital_ids),"hospital_a0750_dossier_providers":len(qualified_provider),
       "hospital_classification":hosp,"exact_examples":dict(focus)},sort_keys=True))
