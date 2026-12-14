"""Cross-check eight reduced public QCOR populations and their separate held receipts.

Run with --runtime pointing at the verified Pages extraction. No private records
are read. Report only population counts, identifiers of editions and digests.
"""
import argparse
from collections import Counter
from datetime import date
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTER = "research/qcor_eight_family_source_use_review_20261204.json"
MANIFEST = "4f056c74aee5d710400dda02cff06c3350f48fa571c883431c9249439d09afe5"
FAMILIES = dict(zip(("FS-%03d" % n for n in range(24,32)),
                    ("transplant","asc","rhc","fqhc","xray","prtf","corf","icf")))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pinned(path, pin):
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == pin["sha256"], "pinned bytes")
    require(len(raw) == pin.get("bytes",len(raw)), "pinned size")
    return json.loads(raw)


def held_receipt(entry, family):
    receipt = entry["native_receipt"]
    raw = (ROOT / receipt["path"]).read_bytes()
    require(hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==receipt["git_blob"],"receipt pin")
    doc = json.loads(raw)
    result = (doc["families"][family] if "families" in doc else doc)["result"]
    require(result["manifest_sha256"] == entry["manifest_sha256"] and
            result["source_sha256"] == entry["source_sha256"] and
            result["source_observations"] == entry["source_observations"], "receipt population")
    require(entry["public_admission"] == "HOLD" and not entry["authority_partition_verified"]
            and not entry["source_authority_field_present"] and not entry["public_promotion"]
            and not result["public_promotion"] and result["retained_public_rows"] == 0, "review scope")
    require(sum(result["summary"]["registry_association_states"].values()) == entry["source_observations"],
            "registry states do not partition observations")
    return result


def reduced(base, manifest, sid):
    source = manifest["sources"][sid]
    require(source["directory_candidate_family"] is None and source["fields"] ==
            ["source_ordinal","survey_event_id","survey_date","row_kind"],"reduced field scope")
    ordinals, providers, groups, kinds = set(), set(), Counter(), Counter()
    by_day, by_event = Counter(), Counter()
    row_shapes = Counter()
    buckets = sorted(k for k in manifest["shards"] if k.startswith(sid+"-"))
    for bucket in buckets:
        pin = manifest["shards"][bucket]
        pack = pinned(base / "shards" / (bucket+".json"), pin)
        require(pack["bucket"]==bucket and pack["source_id"]==sid
                and pack["source_sha256"]==source["source_sha256"],"shard identity")
        require(len(pack["records"])==pin["provider_keys"],"provider count")
        before = len(ordinals)
        for ccn, value in pack["records"].items():
            require(ccn not in providers and bucket == f"{sid}-{sum(map(ord,ccn))%32:02d}"
                    and value["directory_candidates"]==[] and value["rows"],"provider partition")
            providers.add(ccn)
            for ordinal,event,day,kind in value["rows"]:
                require(type(ordinal) is int and ordinal not in ordinals and event and
                        date.fromisoformat(day).isoformat()==day,"observation identity")
                ordinals.add(ordinal)
                kinds[kind]+=1
                groups[ccn,event,day]+=1
                row_shapes[ccn,event,day,kind]+=1
        require(len(ordinals)-before==pin["rows"],"shard rows")
    for ccn,event,day in groups:
        by_day[ccn,day]+=1
        by_event[ccn,event]+=1
    require(len(ordinals) and min(ordinals)==2 and max(ordinals)==len(ordinals)+1,"ordinal coverage")
    require({"ccns":len(providers),"rows":len(ordinals),"events":len(groups),"kinds":dict(kinds)}
            == source["expected"],"population mismatch")
    return dict(shards=len(buckets),rows=len(ordinals),source_ids=len(providers),
                exact_event_groups=len(groups),kinds=dict(kinds),
                provider_days_with_multiple_events=sum(n>1 for n in by_day.values()),
                groups_lost_by_ignoring_event_id=len(groups)-len(by_day),
                provider_events_with_multiple_dates=sum(n>1 for n in by_event.values()),
                rows_lost_if_ordinal_discarded_and_literals_deduplicated=len(ordinals)-len(row_shapes),
                source_sha256=source["source_sha256"])


def audit(runtime):
    reg=json.loads((ROOT/REGISTER).read_bytes())
    base=runtime/"web/cms-qcor-extension"
    manifest=pinned(base/"manifest.json",{"sha256":MANIFEST})
    comparison={}
    for sid,family in FAMILIES.items():
        entry=reg["families"][family]
        private=held_receipt(entry,family)
        public=reduced(base,manifest,sid)
        require(manifest["sources"][sid]["family"]==family and
                public["source_sha256"]!=private["source_sha256"],"edition separation")
        comparison[family]=dict(source_id=sid,reduced=public,held_source_sha256=private["source_sha256"],
                                held_rows=private["source_observations"],
                                held_registry_states=private["summary"]["registry_association_states"])
    require(sum(v["held_rows"] for v in comparison.values())==reg["source_observations"]==476550,
            "held total")
    totals={k:sum(v["reduced"][k] for v in comparison.values()) for k in (
        "shards","rows","exact_event_groups","provider_days_with_multiple_events",
        "groups_lost_by_ignoring_event_id","provider_events_with_multiple_dates",
        "rows_lost_if_ordinal_discarded_and_literals_deduplicated")}
    return dict(reduced_manifest_sha256=MANIFEST,reduced_population=totals,families=comparison,
                public_admission_from_held=0,private_inputs_read=False,public_promotion=False,
                limits="Distinct editions. No row crosswalk, authority attribution or additive coverage. "
                       "Retain family, edition, provider identifier, literal event, date and row ordinal.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runtime",type=Path,required=True)
    print(json.dumps(audit(p.parse_args().runtime),sort_keys=True))
