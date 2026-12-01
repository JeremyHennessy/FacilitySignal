"""Authorized local-only unified facility dossier using existing verified archives.

Directory identity is a source record, not a property. Source candidates and
observations retain source granularity and edition. CI emits aggregate checks
only; private profiles are written outside the repository, never served.
"""
import argparse
import json
import os
import re
import tempfile
from collections import Counter,defaultdict
from contextlib import closing
from pathlib import Path

import azure_national_archive as archive
import institutional_observations as inst
from build_combined import require,readonly,check_integrity,sha
from scripts import cross_source_candidate_evidence as cross
from scripts import audit_azure_archive_inventory as inv, azure_verified_extension as ext, azure_source_archive as storage
from scripts import archive_usgs_hospital_structures as usgs
from scripts import archive_epa_air_institutional as air
from scripts import archive_echo_air_emissions_institutional as echo
from scripts import archive_hrsa_fixed_sites as hrsa_sites
from scripts import archive_epa_frs_institutional as frs
from scripts import reconcile_hospital_county_membership as county
from scripts.public_identity_candidate_audit import load as load_directories

ROOT=Path(__file__).resolve().parents[1]
USGS=usgs.KEY
AIR=air.KEY
ECHO=echo.KEY
HRSA_FIXED=hrsa_sites.KEY
HRSA_FIXED_PIN="3e0c54a9224f81385ee11886f67ae2dbbda47fb61cc39787faecc63731f74aeb"
HRSA_FIXED_BASE_RECEIPT="6fbcdfb7f1e4491b0874127ded141dd58e0fef95fe2dec57be64f0469167ab9e"
HRSA_FIXED_LANE="hrsa-fixed-sites"
INSTITUTIONAL="institutional-field-observations"
EXTRA={
    AIR:"ca3c82cc6ace63a956938dd2f42808749f774cf767fe8af3a3e6be2616a1123f",
    ECHO:"c50fbf73ea027e155500d6bb1a032e2f03666ca0dcce7906705a08c58c65b4ae",
    USGS:"841a46a61d75088b94e676149a5bb56ae7d47cdd9c1816981f2683b6a4797af1",
    INSTITUTIONAL:"c19f08e7c24abf2469d161105f487cd36ef8fc9e2fa725ef64164e4e90e8736c",
    county.CENSUS:"33b43a981034e9be62c5840062704b72165a02d233574069650e3f3892b63337",
    county.FEMA:"ed476e5ceaa5dae8fa8aee295d558e9ea527391aecfee5b448fd36d0c5a35524",
}
LANES=tuple(cross.LANES)+("usgs-structures","epa-icis-air")
CONTRACT={
    "epa-icis-air":("registry",("program_key",),("reported_state",)),
    "epa-frs":("registry",("registry_id",),("reported_state",)),
    "epa-rcra":("registry",("program_key","activity_location"),("reported_state",)),
    "epa-npdes":("registry",("program_key","activity_location"),("reported_state",)),
    "hrsa-awarded":("grant_program_rows",("source_ordinal",),("award_year","activity_code","area_code","area_name","program_name","reported_state")),
    "hrsa-active":("grant_program_rows",("source_ordinal",),("award_year","activity_code","area_code","area_name","program_name","reported_state")),
    "mn-boiler":("equipment",("source_ordinal",),("reported_type","reported_use","reported_inspection_date","reported_expiration_date","reported_status","reported_year")),
    "mn-elevator":("equipment",("source_ordinal",),("reported_type","reported_use","reported_inspection_date","reported_expiration_date","reported_status","reported_year")),
    "usgs-structures":("structures",("objectid",),("reported_state","point_location_type","admin_type")),
}
SECTIONS={
    "epa-icis-air":"air_regulatory_history",
    "epa-frs":"environmental_registry","epa-rcra":"hazardous_waste_history","epa-npdes":"wastewater_history",
    "hrsa-awarded":"reported_grant_program","hrsa-active":"reported_grant_program",
    "mn-boiler":"boiler_registration","mn-elevator":"elevator_registration","usgs-structures":"mapped_structure"
}
LIMITS={
    "epa-icis-air":"Historical source-table/year or unresolved-date counts; not distinct incidents, current violations, emissions, permits, operating status or compliance.",
    "epa-frs":"Registry and program acronym counts, not confirmed site, active permits or compliance.",
    "epa-rcra":"Historical source-table/year counts, not unique violations or present compliance.",
    "epa-npdes":"Historical Part 1 source-table/year counts, not effluent or present compliance.",
    "hrsa-awarded":"Reported award program attributes, not confirmed recipient, amount or purchasing intent; cohorts may overlap.",
    "hrsa-active":"Reported active-cohort program attributes, not verified current award status or recipient; cohorts may overlap.",
    "mn-boiler":"Source-reported registration type and dates, not confirmed property/equipment identity or current compliance.",
    "mn-elevator":"Source-reported registration type and dates, not confirmed property/equipment identity or current compliance.",
    "usgs-structures":"July 2024 refresh-label mapped inpatient building/complex feature, not confirmed building or campus."
}

def exact_rows(db,table,keys,native,fields):
    # All SQL table/column identifiers come from fixed contracts, never user input.
    where=" AND ".join(k+"=?" for k in keys)
    return db.execute("SELECT "+",".join(fields)+" FROM "+table+" WHERE "+where+" ORDER BY "+",".join(fields),native).fetchall()

def details(db,lane,native):
    table,keys,fields=CONTRACT[lane]
    require(len(keys)==len(native),"dossier native key grain")
    rows=exact_rows(db,table,keys,native,fields)
    require(len(rows)==1,"dossier candidate missing its native observation")
    result=dict(zip(fields,rows[0]))
    if lane.startswith("epa-"):
        result["reported_naics_codes"]=[r[0] for r in exact_rows(db,"naics",keys,native,("reported_code",))]
        if lane=="epa-frs":
            result["reported_program_acronym_counts"]=[{"program_acronym":k,"reported_rows":n} for k,n in exact_rows(db,"program_counts",keys,native,("program_acronym","reported_rows"))]
        else:
            result["historical_source_table_counts"]=[{"source_table":t,"reported_year_or_state":y,"source_rows":n} for t,y,n in exact_rows(db,"historical_source_counts",keys,native,("source_table","date_year_or_state","source_rows"))]
    return result

def catalog(packs):
    result={}
    for dataset,pack in packs.items():
        for row in pack["records"]:
            key=(dataset,row["state"],row["ccn"])
            require(key not in result and len(key)==3 and isinstance(key[2],str),"dossier directory key")
            # Only already published directory label and city, not a new street/location projection.
            result[key]={"dataset":dataset,"state":row["state"],"ccn":row["ccn"],
                         "name":row["name"],"city":row["city"],"directory_release":pack["release"]}
    return result

def institutional(db,prior,packs,pins):
    check_integrity(db)
    releases={s:(rel,raw,d,n) for s,rel,raw,d,n in db.execute("SELECT source,release,source_sha256,directory_sha256,provider_count FROM candidate_release")}
    require(set(releases)==set(prior["sources"])==set(inst.RULES),"dossier institutional source scope")
    fields={}; values={}; counts=Counter()
    for source,s in prior["sources"].items():
        require(releases[source]==(s["release"],s["source_sha256"],s["public_sha256"],s["providers"])
                and pins[source]["sha256"]==s["public_sha256"] and pins[source]["release"]==s["release"],
                "dossier institutional parent release")
        expected={(source,r["state"],r["ccn"]) for r in packs[source]["records"]}
        actual={(source,st,c) for c,st in db.execute("SELECT ccn,state FROM candidate_provider WHERE source=?",(source,))}
        require(actual==expected and len(actual)==s["providers"],"dossier institutional membership")
        for k in expected:values[k]={}
        for field,raw,meaning,domain in db.execute("SELECT field,raw_header,meaning,domain_json FROM candidate_field WHERE source=?",(source,)):
            require(field in inst.RULES[source] and (raw,json.loads(domain),meaning)==inst.RULES[source][field],"dossier field contract")
            fields[(source,field)]={"raw_header":raw,"meaning":meaning,"domain":json.loads(domain),"release":s["release"],"source_sha256":s["source_sha256"]}
        require({k[1] for k in fields if k[0]==source}==set(inst.RULES[source]),"dossier field membership")
    for source,ccn,st,field,value in db.execute("SELECT source,ccn,state,field,value_state FROM candidate_observation"):
        key=(source,st,ccn);f=fields.get((source,field))
        require(key in values and f is not None and value in f["domain"].values() and field not in values[key],"dossier observation domain")
        values[key][field]=value;counts[(source,field,value)]+=1
    for key,v in values.items():
        require(set(v)==set(inst.RULES[key[0]]),"dossier incomplete institutional record")
    for source,s in prior["sources"].items():
        for field,expected in s["fields"].items():
            require({v:n for (a,b,v),n in counts.items() if (a,b)==(source,field)}==expected,"dossier observation count parity")
    require(len(values)==prior["source_records"] and sum(counts.values())==prior["observations"] and len(fields)==prior["field_rules"],"dossier institutional totals")
    return values,fields

def restore_extra(store,national,ledger,key,root):
    matches=[p for p in ledger["receipts"] if p["key"]==key and p["source_sha256"]==EXTRA[key]]
    require(len(matches)==1,"dossier missing exact archive")
    pin=matches[0];name=storage.prefix_for(key,pin["source_sha256"])+"/complete.json"
    rec,digest,head=ext.read_small(store,name);inv.source_matches(rec,pin,national)
    root.mkdir(mode=0o700)
    for f in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+f["path"],f,root/f["path"])
    require(ext.read_small(store,name,digest)[2]==head,"dossier source receipt changed")
    return rec,root/"projection.sqlite3",{"key":key,"source_sha256":pin["source_sha256"],"completion_receipt_sha256":digest,"checksum_files":len(rec["files"])}

def geography(census_db,fema_db,provider_keys,census_rec,fema_rec,directory_pins):
    check_integrity(census_db);check_integrity(fema_db)
    identity=census_rec["publisher"]["identity"]
    require(identity["directory_sha256"]==directory_pins["hospital"]["sha256"] and identity["directory_release"]==directory_pins["hospital"]["release"],"dossier geography parent edition")
    c=census_db.execute("SELECT source_ordinal,provider_state,provider_ccn,match_indicator,match_type,candidate_county_fips,candidate_tract_geoid FROM geography_candidates ORDER BY source_ordinal").fetchall()
    f=[r[0] for r in fema_db.execute("SELECT fips FROM counties ORDER BY fips")]
    check=county.reconcile(c,f)
    cs=census_rec["summary"];fs=fema_rec["summary"];d=check["dispositions"]
    require(len(c)==cs["stored_candidate_rows"] and len(f)==fs["county_fips_count"]
            and d["unresolved_geography"]==cs["unresolved_provider_rows"]
            and d["candidate_county_present_in_fema"]+d["candidate_county_absent_from_fema"]==cs["range_geography_candidates"],"dossier geography count parity")
    result={};fips=set(f)
    for _,st,ccn,indicator,kind,code,_ in c:
        key=("hospital",st,ccn)
        require(key in provider_keys and key not in result,"dossier geography provider membership")
        result[key]={"reported_match_indicator":indicator,"reported_match_type":kind,"candidate_county_fips":code,
                     "fema_county_reference_membership":"not_resolved" if code is None else "present" if code in fips else "absent",
                     "scope":"Address-range county candidate only, not verified location or facility exposure. No FEMA score or property-risk attribution."}
    return result,check

def build_profile(key,providers,values,fields,observations,geo):
    require(key in providers,"dossier unknown source-directory record")
    vals=values.get(key)
    institutional_fields=[] if vals is None else [
        {"field":field,"value_state":value,**{k:v for k,v in fields[(key[0],field)].items() if k!="domain"}}
        for field,value in sorted(vals.items())]
    source_evidence=observations.get(key,[])
    return {"provider_directory_record":providers[key],"identity_status":"source_record_not_canonical_property",
            "institutional":{"status":"source_reported" if vals is not None else "not_observed_in_selected_archives",
                             "fields":institutional_fields},
            "candidate_evidence":{"status":"unconfirmed_candidates" if source_evidence else "not_observed_in_selected_archives",
                                  "observations":source_evidence},
            "geography":{"status":"range_candidate_outcome" if key in geo else "not_observed_in_selected_archives",
                         "evidence":geo.get(key)},
            "property_identity":"unresolved","legal_ownership":"not_established_by_this_dossier",
            "current_compliance":"not_established_by_this_dossier","public_promotion":False}

def annual_emission_index(db,eligible):
    # Preserve native ordinals and all unit states, including repeated projected
    # groups. No conversion, aggregation or duplicate deletion.
    require(tuple(r[1] for r in db.execute("PRAGMA table_info(emissions)"))==echo.COLUMNS,
            "dossier ECHO column scope")
    result=defaultdict(list);seen=set()
    for row in db.execute("SELECT "+",".join(echo.COLUMNS)+" FROM emissions ORDER BY source_ordinal"):
        item=dict(zip(echo.COLUMNS,row));key=item.pop("registry_id")
        require(key in eligible and type(item["source_ordinal"]) is int and item["source_ordinal"]>0
                and item["source_ordinal"] not in seen,"dossier ECHO native observation")
        seen.add(item["source_ordinal"])
        result[key].append(item)
    return dict(result)


def annual_emission_section(registry,by_registry,receipt):
    rows=by_registry.get(registry,[])
    return {"status":"source_observed" if rows else "not_observed_in_selected_edition",
            "relationship":"exact_FRS_registry_literal_via_unconfirmed_provider_candidate",
            "source_sha256":receipt["source_sha256"],
            "completion_receipt_sha256":receipt["completion_receipt_sha256"],
            "observations":rows,
            "scope":"Native annual source observations. Program IDs were omitted by the archive projector; repeated projected groups are not deleted. No cross-program sums, unit conversions, confirmed property, exposure, installed equipment, current compliance or risk inference."}


def fixed_site_candidates(db,identity_index,eligible,summary):
    """Exact normalized name/address/city/state/ZIP5 agreement, not a canonical link."""
    check_integrity(db)
    columns=tuple(r[1] for r in db.execute("PRAGMA table_info(sites)"))
    required=("source_ordinal","site_id","site_name","site_address","site_city","site_state","site_postal",
              "reported_location_type","reported_setting","reported_organization_id")
    optional=("reported_hours_text","reported_operator_text","reported_schedule_text",
              "reported_scope_date_text","reported_record_date_text")
    require(list(columns)==summary["retained_columns"] and set(required)<=set(columns)
            and set(columns)<=set(required+optional),"HRSA dossier fixed-site schema")
    selected=required+tuple(k for k in optional if k in columns)
    result=[];seen=set();ordinals=set();counts=Counter();provider_keys=set()
    for row in db.execute("SELECT "+",".join(selected)+" FROM sites ORDER BY source_ordinal"):
        item=dict(zip(selected,row))
        ordinal=item["source_ordinal"];site_id=item["site_id"].strip()
        require(type(ordinal) is int and ordinal>0 and ordinal not in ordinals and
                re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,79}",site_id) is not None and site_id not in seen,
                "HRSA dossier fixed-site native key")
        seen.add(site_id);ordinals.add(ordinal)
        require(all(isinstance(v,str) and len(v)<=2000 and not hrsa_sites.EXCLUDED.search(v)
                    and not any(ord(c)<32 for c in v) for k,v in item.items() if k!="source_ordinal")
                and hrsa_sites.prior.norm(item["reported_location_type"]) in {"permanent","seasonal"}
                and not hrsa_sites.missing(item["site_address"]) and not hrsa_sites.missing(item["site_postal"]),
                "HRSA dossier fixed-site exclusion")
        ident=frs.identity(*(item[k] for k in ("site_name","site_address","site_city","site_state","site_postal")))
        matches=tuple(sorted(set(identity_index.get(ident,())))) if ident else ()
        counts["site_observations_checked"]+=1
        if ident is None:counts["ineligible_exact_text"]+=1;continue
        if not matches:counts["no_exact_candidate"]+=1;continue
        counts["matched_native_sites"]+=1
        counts["ambiguous_native_sites"]+=len(matches)>1
        # Do not copy site address/name or contact/location details into the dossier.
        source_fields={k:item[k] for k in ("site_state","reported_location_type","reported_setting",
                       "reported_organization_id")+optional if k in item}
        for key in matches:
            require(key in eligible,"HRSA dossier candidate outside pinned directory")
            result.append((ordinal,site_id,key,source_fields))
            provider_keys.add(key)
    require(len(seen)==counts["site_observations_checked"]==summary["stored_rows"]
            ==counts["ineligible_exact_text"]+counts["no_exact_candidate"]+counts["matched_native_sites"],
            "HRSA dossier fixed-site source parity")
    require(len(result)==len({(o,s,k) for o,s,k,_ in result}),"HRSA dossier duplicate pair")
    return result,{**dict(counts),"candidate_pairs":len(result),"distinct_candidate_provider_keys":len(provider_keys)}


def verify_fixed_site_directory_scope(index,index_pins,dir_pins,eligible):
    # The market summary covers seven directories and has SHA-256/release/rows.
    # FRS matching deliberately covers five fixed institutional categories and pins Git blobs separately.
    require(set(dir_pins)=={"hospital","nursing","dialysis","rehabilitation","long-term-hospital","hospice","home-health"}
            and set(frs.PACKS)=={"hospital","nursing","dialysis","rehabilitation","long-term-hospital"},
            "dossier HRSA directory scope")
    expected={}
    for k,(blob,n) in frs.PACKS.items():
        v=dir_pins[k]
        require(v["rows"]==n,"dossier HRSA directory count")
        expected[k]={"git_blob":blob,"sha256":v["sha256"],"release":v["release"],"source_rows":n}
    require(index_pins==expected and {key for keys in index.values() for key in keys}==eligible,
            "dossier HRSA exact directory parent")
    require(all(key[0] in expected for key in eligible),"dossier HRSA candidate directory scope")


def attach_fixed_sites(store,national,ledger,root,dir_pins,eligible,observations,pairs,receipts):
    pins=[p for p in ledger["receipts"] if p["key"]==HRSA_FIXED and p["source_sha256"]==HRSA_FIXED_PIN]
    require(len(pins)==1 and pins[0]["base_receipt_sha256"]==HRSA_FIXED_BASE_RECEIPT,
            "HRSA dossier exact archive pin")
    path=storage.prefix_for(HRSA_FIXED,HRSA_FIXED_PIN)+"/complete.json"
    rec,digest,head=ext.read_small(store,path)
    inv.source_matches(rec,pins[0],national)
    require(rec["summary"]["stored_rows"]==pins[0]["observations"]==16646,
            "HRSA dossier pinned observation count")
    restored=hrsa_sites.recover(store,national,rec,root)
    require(restored["status"]=="PASS" and restored["checksum_files"]==2 and
            restored["restored_site_observations"]==16646,"HRSA dossier verified restoration")
    require(ext.read_small(store,path,digest)[2]==head,"HRSA dossier receipt changed")
    index,index_pins,_=frs.load_directory()
    verify_fixed_site_directory_scope(index,index_pins,dir_pins,eligible)
    with closing(readonly(root/"projection.sqlite3")) as db:
        matched,counts=fixed_site_candidates(db,index,eligible,rec["summary"])
    for ordinal,site_id,key,fields in matched:
        native=json.dumps([ordinal,site_id],separators=(",",":"))
        pair=(HRSA_FIXED_LANE,native,*key)
        require(pair not in pairs,"HRSA dossier duplicate attached pair")
        pairs.add(pair)
        observations[key].append({"edition":HRSA_FIXED_LANE,"section":"reported_fixed_health_center_site",
            "source_native_key":[ordinal,site_id],"source_sha256":HRSA_FIXED_PIN,
            "relationship":"unconfirmed_candidate","source_fields":fields,
            "scope":"Exact source text candidate only. HRSA site and reported organization identifiers are source-native, not verified CMS identity, legal ownership, operation or installed equipment. Dates/hours remain source literals."})
    receipts[HRSA_FIXED_LANE]={"archive_key":HRSA_FIXED,"source_sha256":HRSA_FIXED_PIN,
            "completion_receipt_sha256":digest,"candidate_pairs":len(matched),"checksum_files":2}
    return {**counts,"receipt":receipts[HRSA_FIXED_LANE],"directory_pins":index_pins,
            "confirmed_provider_links":0,"confirmed_properties":0,"public_promotion":False}


def qualify(store,root,ledger):
    inv.totals(ledger)
    packs,dir_pins=load_directories(ROOT);providers=catalog(packs)
    old=root/"prior_candidates";old.mkdir(mode=0o700)
    pairs,receipts,eligible=cross.restore(store,old,ledger)
    national=ext.national_manifest(store)
    extra={k:restore_extra(store,national,ledger,k,root/k) for k in EXTRA}
    u,up,ur=extra[USGS];usgs.recover(up,u["summary"])
    require(u["publisher"]["identity"]["directory_pins"]=={k:{"git_blob":v["git_blob"],"sha256":dir_pins[k]["sha256"],"release":dir_pins[k]["release"],"source_rows":dir_pins[k]["rows"]} for k,v in u["publisher"]["identity"]["directory_pins"].items()},"dossier USGS parent edition")
    with closing(readonly(up)) as db:
        for i,d,st,c in db.execute("SELECT objectid,dataset,provider_state,ccn FROM provider_candidates"):
            require((d,st,c) in eligible,"dossier USGS candidate outside eligible directory")
            item=("usgs-structures",json.dumps([i],separators=(",",":")),d,st,c)
            require(item not in pairs,"dossier USGS duplicate pair")
            pairs.add(item)
    require(sum(p[0]=="usgs-structures" for p in pairs)==u["summary"]["candidate_pair_rows"],"dossier USGS pair parity")
    receipts["usgs-structures"]={"archive_key":USGS,"source_sha256":EXTRA[USGS],"completion_receipt_sha256":ur["completion_receipt_sha256"],"candidate_pairs":u["summary"]["candidate_pair_rows"],"checksum_files":ur["checksum_files"]}
    ar,ap,ar_receipt=extra[AIR];air.recover(ap,ar["summary"])
    require(ar["publisher"]["identity"]["directory_pins"]=={k:{"git_blob":v["git_blob"],"sha256":dir_pins[k]["sha256"],"release":dir_pins[k]["release"],"source_rows":dir_pins[k]["rows"]} for k,v in ar["publisher"]["identity"]["directory_pins"].items()},"dossier ICIS-Air parent edition")
    with closing(readonly(ap)) as db:
        for k,d,st,c in db.execute("SELECT program_key,dataset,provider_state,ccn FROM provider_candidates"):
            require((d,st,c) in eligible,"dossier ICIS-Air candidate outside eligible directory")
            item=("epa-icis-air",json.dumps([k],separators=(",",":")),d,st,c)
            require(item not in pairs,"dossier ICIS-Air duplicate pair")
            pairs.add(item)
    require(sum(p[0]=="epa-icis-air" for p in pairs)==ar["summary"]["candidate_pair_rows"],"dossier ICIS-Air pair parity")
    receipts["epa-icis-air"]={"archive_key":AIR,"source_sha256":EXTRA[AIR],"completion_receipt_sha256":ar_receipt["completion_receipt_sha256"],"candidate_pairs":ar["summary"]["candidate_pair_rows"],"checksum_files":ar_receipt["checksum_files"]}
    er,ep,echo_receipt=extra[ECHO]
    identity=er["publisher"]["identity"]
    require(identity["parent_source_sha256"]==receipts["epa-frs"]["source_sha256"]
            and identity["parent_receipt_sha256"]==receipts["epa-frs"]["completion_receipt_sha256"],
            "dossier ECHO exact FRS parent")
    audit=json.loads((ep.parent/"audit.json").read_text())
    require(audit["publisher"]==er["publisher"] and audit["summary"]==er["summary"]
            and audit["projection_sha256"]==sha(ep),"dossier ECHO audit parity")
    with closing(readonly(old/"epa-frs"/"projection.sqlite3")) as db:
        registry_keys={x[0] for x in db.execute("SELECT registry_id FROM registry")}
    require(len(registry_keys)==er["summary"]["parent_registry_keys"]==420,"dossier ECHO parent count")
    require(echo.recover(ep,er["summary"],registry_keys)==14073,"dossier ECHO recovery count")
    with closing(readonly(ep)) as db:echo_rows=annual_emission_index(db,registry_keys)
    require(len(echo_rows)==94 and sum(map(len,echo_rows.values()))==14073,"dossier ECHO retained row parity")
    echo_links=Counter();echo_providers=set();echo_matched_registries=set()
    observations=defaultdict(list);lane_counts=Counter()
    for lane in LANES:
        path=ap if lane=="epa-icis-air" else up if lane=="usgs-structures" else old/lane/"projection.sqlite3"
        current=[p for p in pairs if p[0]==lane]
        with closing(readonly(path)) as db:
            check_integrity(db);by_native={}
            for _,native,*key in sorted(current):
                key=tuple(key)
                require(key in providers,"dossier candidate outside directory")
                if native not in by_native:
                    by_native[native]=details(db,lane,tuple(json.loads(native)))
                    if lane=="epa-frs":
                        by_native[native]["related_annual_emissions"]=annual_emission_section(json.loads(native)[0],echo_rows,echo_receipt)
                if lane=="epa-frs":
                    registry=json.loads(native)[0]
                    section=by_native[native]["related_annual_emissions"]
                    if section["observations"]:
                        echo_links["frs_candidate_pairs_with_emissions"]+=1
                        echo_links["candidate_observation_instances"]+=len(section["observations"])
                        echo_matched_registries.add(registry);echo_providers.add(key)
                observations[key].append({"edition":lane,"section":SECTIONS[lane],"source_native_key":json.loads(native),
                                          "source_sha256":receipts[lane]["source_sha256"],"relationship":"unconfirmed_candidate",
                                          "source_fields":by_native[native],"scope":LIMITS[lane]})
                lane_counts[lane]+=1
        require(lane_counts[lane]==receipts[lane]["candidate_pairs"],"dossier candidate row parity")
    fixed_site_result=attach_fixed_sites(store,national,ledger,root/HRSA_FIXED,dir_pins,eligible,observations,pairs,receipts)
    lane_counts[HRSA_FIXED_LANE]=fixed_site_result["candidate_pairs"]
    ic,ip,ir=extra[INSTITUTIONAL]
    prior=json.loads((ROOT/"research/institutional_observations_qualification_20261126.json").read_text())
    with closing(readonly(ip)) as db:values,fields=institutional(db,prior,packs,dir_pins)
    c,cp,cr=extra[county.CENSUS];f,fp,fr=extra[county.FEMA]
    with closing(readonly(cp)) as cdb,closing(readonly(fp)) as fdb:geo,geo_check=geography(cdb,fdb,providers,c,f,dir_pins)
    counts=Counter();edition_overlap=Counter()
    for key in providers:
        dossier=build_profile(key,providers,values,fields,observations,geo)
        n=len(dossier["candidate_evidence"]["observations"]);m=len(dossier["institutional"]["fields"])
        counts["dossiers_checked"]+=1
        counts["institutional_field_observations"]+=m
        counts["candidate_observations"]+=n
        counts["with_institutional"]+=bool(m)
        counts["with_candidate_evidence"]+=bool(n)
        counts["with_both_institutional_and_candidates"]+=bool(m and n)
        counts["with_geography_outcome"]+=key in geo
        counts["with_any_selected_evidence"]+=bool(m or n or key in geo)
        counts["with_all_three_evidence_families"]+=bool(m and n and key in geo)
        if n:edition_overlap[len({x["edition"] for x in dossier["candidate_evidence"]["observations"]})]+=1
        require(dossier["public_promotion"] is False and dossier["property_identity"]=="unresolved","dossier claim boundary")
    require(counts["candidate_observations"]==len(pairs)==sum(lane_counts.values())
            and counts["institutional_field_observations"]==prior["observations"]
            and counts["with_candidate_evidence"]==len(observations)
            and counts["with_geography_outcome"]==len(geo),"dossier full reconciliation")
    echo_attached_rows=sum(len(echo_rows[k]) for k in echo_matched_registries)
    require(echo_attached_rows<=14073 and echo_links["candidate_observation_instances"]>=echo_attached_rows,
            "dossier ECHO attachment accounting")
    ext.unchanged(store,national)
    result={"status":"PASS",**dict(counts),"candidate_source_editions":len(LANES)+1,
            "candidate_observations_by_edition":dict(lane_counts),"provider_candidate_edition_count_histogram":dict(edition_overlap),
            "geography_membership":geo_check["dispositions"],"candidate_receipts":receipts,
            "institutional_and_geography_receipts":[ir,cr,fr],
            "hrsa_fixed_site_candidates":fixed_site_result,
            "annual_emissions":{"receipt":echo_receipt,"source_registry_keys":len(echo_rows),"source_observations":14073,
                                "registry_keys_with_frs_provider_candidates":len(echo_matched_registries),
                                "distinct_source_observations_attached":echo_attached_rows,
                                "source_observations_without_provider_candidate":14073-echo_attached_rows,
                                "provider_source_records_with_candidate_emissions":len(echo_providers),
                                **dict(echo_links),"unit_conversions":0,"public_promotion":False},
            "checksum_files":sum(x["checksum_files"] for x in receipts.values())+sum(x["checksum_files"] for x in (ir,cr,fr,echo_receipt)),
            "confirmed_properties":0,"confirmed_ownership":0,"property_risk_attributions":0,"canonical_merges":0,
            "publisher_downloads":0,"azure_writes":0,"provider_dossiers_retained_in_ci":0,"public_promotion":False}
    return result,(providers,values,fields,observations,geo)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--provider",nargs=3,metavar=("DATASET","STATE","CCN"));args=p.parse_args()
    require(not args.receipt.exists() and not args.receipt.is_symlink(),"dossier receipt exists")
    if args.provider:
        require(os.environ.get("GITHUB_ACTIONS")!="true" and not args.receipt.resolve().is_relative_to(ROOT),"private dossier output must be local and outside repository")
        require(re.fullmatch(r"[A-Za-z0-9]{6}",args.provider[2]) is not None,"dossier provider identifier")
    archive.run_key(os.environ);os.umask(0o077);store=inv.ReadOnlyAzure(os.environ)
    try:
        with tempfile.TemporaryDirectory(prefix="facilitysignal-private-dossier-") as d:
            report,data=qualify(store,Path(d),json.loads(inv.LEDGER.read_text()))
            output=build_profile(tuple(args.provider),*data) if args.provider else report
            with args.receipt.open("xb") as f:f.write(archive.encode(output))
        print("FACILITYSIGNAL_PRIVATE_DOSSIER_WRITTEN" if args.provider else "FACILITYSIGNAL_UNIFIED_DOSSIER_VERIFIED "+json.dumps(report,sort_keys=True),flush=True)
    except Exception as exc:
        print("FACILITYSIGNAL_UNIFIED_DOSSIER_FAILED",type(exc).__name__,str(exc) if type(exc) is ValueError and str(exc).startswith("dossier ") else "",flush=True)
        raise SystemExit(1) from None
    finally:store.close()

if __name__=="__main__":main()
