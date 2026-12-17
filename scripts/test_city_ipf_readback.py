from urllib.request import urlopen
import json,hashlib
BASE='https://jeremyhennessy.github.io/FacilitySignal/product/'
args=type('Args',(),{'live':True})
hha_present=True
if True:
    def hha_bytes(path):
        if args.live:
            with urlopen(BASE+"../web/cms-qcor-hha-factual/"+path,timeout=45) as r:return r.read()
        return (ROOT/"web/cms-qcor-hha-factual"/path).read_bytes()
    if hha_present:
        hha_raw=hha_bytes("manifest.json")
        assert hashlib.sha256(hha_raw).hexdigest()=="5f9b09fa60bec68d849215a0a2fd01cb89893220a4664b1e483079fa03cb2243"
        hha_m=json.loads(hha_raw);hha_fields=hha_m["source"]["fields"]
        assert len(hha_m["shards"])==55 and hha_m["summary"]["source_observations"]==134770 and len(hha_fields)==30
        for hha_state in sorted(hha_m["shards"],key=lambda k:(k!="AL",hha_m["shards"][k]["rows"])):
            hha_raw=hha_bytes("shards/"+hha_state+".json")
            assert hashlib.sha256(hha_raw).hexdigest()==hha_m["shards"][hha_state]["sha256"]
            hha_rows=json.loads(hha_raw)["rows"]
            hha_linked=next((x for x in hha_rows if x[27] and x[4] and x[24]=="nonmemo_tag"),None)
            hha_unresolved=next((x for x in hha_rows if x[24]=="unresolved_tag_kind"),None)
            hha_unlinked=next((x for x in hha_rows if x[4] is None and not x[27]),None)
            if hha_linked and hha_unresolved and hha_unlinked:break
        else:raise AssertionError("No HHA state fixture with all expected row types")
    print("HHA_PASS",hha_state,len(hha_rows))
