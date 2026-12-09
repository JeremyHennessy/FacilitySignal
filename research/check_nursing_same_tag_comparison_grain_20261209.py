"""Audit comparability of same-tag nursing findings in the admitted public pack.

Read-only, exact artifact pin. Outputs aggregate counts and explicitly preselected
fixture CCNs, not full rows or any raw regulatory narrative. A group is tied to a
provider source record, citation family and literal tag in one release. It is
neither a unique site nor a count of incidents, revisits or clinical deterioration.
"""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from datetime import date
import argparse, json, re

MANIFEST="509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948"
FAMILIES=("health_citations","fire_citations")
EXPECTED={"health_citations":418682,"fire_citations":200387}
COLUMNS=("survey_date","survey_type","tag","category","tag_description","scope_severity",
         "reported_correction_wording","correction_evidence","reported_correction_date","correction_date_evidence")
FIXTURES={("AZ","035250","health_citations","F0600"),("NY","335148","fire_citations","K0281")}
def require(ok,what):
    if not ok: raise ValueError(what)
def digest(raw): return sha256(raw).hexdigest()
def date_shape(s):
    if not isinstance(s,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",s):return False
    try: return date.fromisoformat(s).isoformat()==s
    except ValueError: return False
def group_stats(items):
    by_date=defaultdict(list)
    for _,r in items: by_date[r[0]].append(r)
    eff_dates={x for x in by_date if date_shape(x)}
    vals=lambda i,rs: {r[i] for r in rs if isinstance(r[i],str) and r[i].strip()}
    rows=[r for _,r in items]
    dates={d for d in eff_dates if len(by_date[d])>1}
    change=lambda i: any(len(vals(i,by_date[d]))>1 for d in dates)
    bits={
        "same_tag_groups":1,"retained_rows_in_groups":len(items),
        "multiple_reported_survey_dates_groups":len(eff_dates)>1,
        "multiple_rows_same_survey_date_groups":bool(dates),
        "only_one_reported_survey_date_groups":len(eff_dates)==1,
        "multiple_survey_types_groups":len(vals(1,rows))>1,
        "multiple_scope_severity_codes_groups":len(vals(5,rows))>1,
        "multiple_tag_description_strings_groups":len(vals(4,rows))>1,
        "multiple_categories_groups":len(vals(3,rows))>1,
        "multiple_reported_correction_dates_groups":len({r[8] for r in rows if date_shape(r[8])})>1,
        "mixed_reported_or_missing_correction_date_groups":any(date_shape(r[8]) for r in rows) and not all(date_shape(r[8]) for r in rows),
        "same_survey_date_multiple_scope_severity_codes_groups":change(5),
        "same_survey_date_multiple_survey_types_groups":change(1),
        "same_survey_date_multiple_retained_correction_dates_groups":any(len({r[8] for r in by_date[d] if date_shape(r[8])})>1 for d in dates),
        "groups_with_duplicate_published_tuples":len({tuple(r) for r in rows})<len(rows),
        "extra_identical_published_tuples_in_groups":len(rows)-len({tuple(r) for r in rows}),
        "groups_needing_related_pagination":len(rows)>9,
        "bad_or_missing_survey_dates_in_groups":sum(not date_shape(r[0]) for r in rows)
    }
    return {k:int(v) for k,v in bits.items()}
def audit(root):
    raw=(root/"manifest.json").read_bytes(); require(digest(raw)==MANIFEST,"unknown or changed public pack")
    m=json.loads(raw); require(m["release"]=="2026-10-28" and len(m["shards"])==415,"manifest scope")
    for fam in FAMILIES: require(tuple(m["sources"][fam]["fields"])==COLUMNS,"field order")
    totals={f:Counter() for f in FAMILIES}; samples={}
    providers=set()
    for bucket,p in m["shards"].items():
        raw=(root/"shards"/(bucket+".json")).read_bytes()
        require(len(raw)==p["bytes"] and digest(raw)==p["sha256"],"pinned shard bytes")
        state=bucket.split("-")[0]
        for ccn, record in json.loads(raw)["records"].items():
            require((state,ccn) not in providers,"duplicate provider delivery key")
            providers.add((state,ccn))
            for fam in FAMILIES:
                g=defaultdict(list)
                rows=record[fam]; totals[fam]["source_rows"]+=len(rows)
                for i,r in enumerate(rows,1):
                    require(len(r)==len(COLUMNS),"row shape")
                    tag=r[2]
                    if not isinstance(tag,str) or not re.fullmatch(r"[A-Z][0-9]{4}",tag):
                        totals[fam]["noncanonical_literal_tag_rows"]+=1
                        continue
                    g[tag].append((i,r))
                for tag,items in g.items():
                    if len(items)<2: continue
                    stats=group_stats(items); totals[fam].update(stats)
                    if (state,ccn,fam,tag) in FIXTURES:
                        samples["/".join((state,ccn,fam,tag))]=[
                            dict(position=i,survey_date=r[0],published_scope_severity=r[5],reported_correction_date=r[8])
                            for i,r in items]
    require(len(providers)==14686 and len(samples)==len(FIXTURES),"population and fixture boundary")
    require({f:totals[f]["source_rows"] for f in FAMILIES}==EXPECTED,"full selected row coverage")
    require(sum(totals[f]["same_tag_groups"] for f in FAMILIES)==116557,"independent repeated group reconciliation")
    require(sum(totals[f]["retained_rows_in_groups"] for f in FAMILIES)==279232,"independent group row reconciliation")
    for f,t in totals.items():
        require(t["groups_with_duplicate_published_tuples"]<=t["extra_identical_published_tuples_in_groups"],"duplicate inclusion")
        require(t["same_survey_date_multiple_scope_severity_codes_groups"]<=t["multiple_scope_severity_codes_groups"],"scope inclusion")
        require(t["same_survey_date_multiple_survey_types_groups"]<=t["multiple_survey_types_groups"],"type inclusion")
        require(t["multiple_reported_survey_dates_groups"]+t["only_one_reported_survey_date_groups"]<=t["same_tag_groups"],"date coverage")
    return {"source_edition":m["release"],"public_manifest_sha256":MANIFEST,"verified_shards":len(m["shards"]),
            "provider_source_records":len(providers),"family_counts":totals,"public_only_fixtures":samples,
            "interpretation":"Exact literal fields only. No time trend, distinct inspection, repeat violation or current compliance inferred."}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("public_pack",type=Path)
    print(json.dumps(audit(p.parse_args().public_pack),indent=2,sort_keys=True))
