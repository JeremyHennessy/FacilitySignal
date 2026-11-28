"""Offline aggregate-only qualification of the pinned October CMS Survey Summary.

Default prints a plan; this module makes no network calls and has no writer.
Only an already authorized runner may hand it exact publisher bytes on stdin.
No provider, raw rows, sample values, source bodies or site data are emitted.
"""
import argparse
from collections import Counter
import csv
from dataclasses import dataclass
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
DATASET = "tbry-pc2d"
RELEASE = "2026-10-28"
PROCESSING = "2026-10-01"
URL = "https://data.cms.gov/provider-data/sites/default/files/resources/6207d646a217204ae1c5d0e272dcda96_1792181756/NH_SurveySummary_Oct2026.csv"
SOURCE_SIZE = 9_971_572
SOURCE_SHA = "2aefb25a631161fc060af82bd3fa10923356e08b93d8521f4061051e8271f687"
DIRECTORY_SHA = "36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce"
DIRECTORY_SIZE = 2_221_508
HEADER_SHA = "aeedb401b9f5bfe12df8e2e2c0ed162c7dce693827174c43c770578e0e0fbfd3"
FIELD = "Total Number of Fire Safety Deficiencies"
FIELDS = ("CMS Certification Number (CCN)", "State", "Inspection Cycle", "Processing Date", FIELD)
MAX_BODY_BYTES = 10 * 1024 * 1024
METADATA_MAX_BYTES = 32 * 1024
API_BASE = "https://data.cms.gov/provider-data/api/1/"
STATES = {"blank", "reported_zero", "reported_positive"}
CCN = re.compile(r"[0-9A-Z]{6}")
STATE = re.compile(r"[A-Z]{2}")
COUNT = re.compile(r"[0-9]{1,9}(?:\.0+)?")
LIMITS = ("Historical CMS Survey Summary cycle 1 in the October 2026 edition. A cycle count is not a count "
          "restricted to one standard survey date or one property; it does not establish a current inspection "
          "outcome, an open violation, equipment, occupancy or compliance.")


@dataclass(frozen=True)
class Pins:
    source_bytes: int
    source_sha256: str
    directory_bytes: int
    directory_sha256: str
    header_sha256: str
    columns: int
    directory_rows: int
    cycle_rows: dict
    state_counts: dict

    @property
    def row_count(self):
        return sum(self.cycle_rows.values())


EXACT = Pins(SOURCE_SIZE, SOURCE_SHA, DIRECTORY_SIZE, DIRECTORY_SHA, HEADER_SHA, 42, 14686,
             {"1":14686,"2":14650,"3":14595}, {"blank":19,"reported_zero":7475,"reported_positive":36437})


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def checked_edition(meta, pins=EXACT):
    """Both source observations must attest the same edition and count."""
    expected = {"id":DATASET,"access_level":"public","released":RELEASE,"modified":PROCESSING,"distribution_url":URL,"count":pins.row_count}
    require(type(meta) is dict and meta == expected and type(meta["count"]) is int,
            "Edition/count hold: publisher drift or overlapping December edition")
    return meta


def metadata_pair(admission, pins=EXACT):
    require(type(admission) is dict and set(admission) == {"before","after"}, "Missing two edition observations")
    for phase in ("before","after"):
        checked_edition(admission[phase],pins)


def preflight_http(status, final_url, length, encoding, pins=EXACT):
    """Pure transport policy for a separately approved one-shot reader."""
    require(type(status) is int and status == 200 and final_url == URL, "Denied, redirected or wrong source response")
    require(encoding is None or (isinstance(encoding,str) and encoding.lower() == "identity"), "Encoded source response refused")
    require(pins.source_bytes+1 <= MAX_BODY_BYTES, "Cap can't accommodate exact response and length sentinel")
    if length is not None:
        require(isinstance(length,str) and len(length) <= 8 and re.fullmatch(r"[0-9]+",length) is not None
                and int(length)==pins.source_bytes, "Content-Length missing exact pin")


def read_exact(reader, size, cap):
    """One read at most size + 1; repeated calls and recovery are caller-prohibited."""
    require(type(size) is int and 0 < size < cap, "Need exact bounded input plan")
    raw = reader.read(size+1)
    require(type(raw) is bytes and len(raw)==size, "Exact input byte length drift or truncated/oversize response")
    return raw


def exact_json_keys(pairs):
    result = dict(pairs)
    require(len(result)==len(pairs), "Duplicate JSON key")
    return result


def directory_ids(raw, pins):
    require(type(raw) is bytes and len(raw)==pins.directory_bytes and sha256(raw).hexdigest()==pins.directory_sha256,
            "Public directory pin drift")
    x=json.loads(raw,object_pairs_hook=exact_json_keys)
    require(x["source"]=="nursing" and x["release"]==RELEASE and type(x["row_count"]) is int
            and x["row_count"]==len(x["records"])==pins.directory_rows,"Directory edition/count drift")
    observed={}
    for row in x["records"]:
        ccn,state=row["ccn"],row["state"]
        require(isinstance(ccn,str) and isinstance(state,str) and CCN.fullmatch(ccn) is not None
                and STATE.fullmatch(state) is not None and ccn not in observed,"Directory ID/state malformed or nonunique")
        observed[ccn]=state
    return observed


def qualify(raw, directory, admission, pins=EXACT):
    metadata_pair(admission,pins)
    expected=directory_ids(directory,pins)
    require(type(raw) is bytes and len(raw)==pins.source_bytes and len(raw)<MAX_BODY_BYTES
            and sha256(raw).hexdigest()==pins.source_sha256,"Publisher CSV digest/length drift")
    csv_reader=csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
    columns=next(csv_reader,[])
    require(len(columns)==pins.columns==len(set(columns)) and all(f in columns for f in FIELDS)
            and sha256("\n".join(columns).encode()).hexdigest()==pins.header_sha256,"Publisher CSV header/reorder drift")
    projected=[columns.index(f) for f in FIELDS]
    keys=set()
    cycle_counts=Counter()
    per_cycle={x:Counter() for x in pins.cycle_rows}
    n=0
    for n,row in enumerate(csv_reader,1):
        require(n<=pins.row_count and len(row)==pins.columns,"Row count or CSV width drift")
        uid,state,cycle,processing,token=(row[i] for i in projected)
        require(uid in expected and expected[uid]==state,"Source CCN/state fails exact directory membership")
        require(cycle in per_cycle and processing==PROCESSING,"Cycle or processing date drift")
        require((uid,cycle) not in keys,"Nonunique CCN/cycle (including exact duplicate)")
        keys.add((uid,cycle))
        cycle_counts[cycle]+=1
        count=token.strip()
        if count=="":
            status="blank"
        else:
            require(COUNT.fullmatch(count) is not None,"Unqualified count token")
            status="reported_zero" if int(count.split(".",1)[0])==0 else "reported_positive"
        per_cycle[cycle][status]+=1
    require(n==pins.row_count and cycle_counts==pins.cycle_rows,"Row count or cycle totals drift")
    require({ccn for ccn,cycle in keys if cycle=="1"}==set(expected),"Cycle-1 cohort incomplete")
    require(sum(per_cycle.values(),Counter())==pins.state_counts,"All-cycle published count-state checksum drift")
    return {
        "kind":"cms_nursing_cycle1_fire_summary_offline_aggregate","publisher_dataset":DATASET,
        "release":RELEASE,"processing_date":PROCESSING,"publisher_distribution":URL,"source_bytes":pins.source_bytes,
        "source_sha256":pins.source_sha256,"public_directory_sha256":pins.directory_sha256,"source_header_sha256":pins.header_sha256,
        "count_field":FIELD,"cycle_1_exact_ccn_state_rows":cycle_counts["1"],"source_rows":n,
        "source_cycle_rows":dict(cycle_counts),"source_all_cycle_count_states":pins.state_counts,
        "cycle_1_count_states":{k:per_cycle["1"][k] for k in sorted(STATES)},
        "duplicate_source_ccn_cycle_rows":0,"retained_provider_rows":0,"publication_clearance":"pending","scope":LIMITS,
    }


def plan():
    return {"execution":"offline qualification only; no source I/O in this module",
            "source":{"id":DATASET,"access_level":"public","released":RELEASE,"modified":PROCESSING,"distribution_url":URL,"count":EXACT.row_count},
            "validations":{"source_bytes":EXACT.source_bytes,"source_sha256":EXACT.source_sha256,
                "directory_sha256":EXACT.directory_sha256,"header_sha256":EXACT.header_sha256,
                "columns":EXACT.columns,"cycles":EXACT.cycle_rows,"all_cycle_state_counts":EXACT.state_counts},
            "separate_transport_requirements":{"metadata_url":API_BASE+"metastore/schemas/dataset/items/"+DATASET,
                "count_url":API_BASE+"datastore/query/"+DATASET+"/0?limit=1&offset=0",
                "count_response_records_discarded":True,"max_metadata_bytes_per_response":METADATA_MAX_BYTES,
                "metadata_observations":2,"max_catalog_and_count_requests":4,
                "max_publisher_response_body_bytes_all_requests":EXACT.source_bytes+1+4*METADATA_MAX_BYTES,
                "no_latest_or_december_substitution":True,
                "max_body_bytes":MAX_BODY_BYTES,"bounded_source_read_bytes":EXACT.source_bytes+1,
                "max_csv_requests":1,"timeout_seconds":25,"accept_encoding":"identity","retry":False,
                "redirect":False,"ephemeral_input":True,"raw_writes":False,"publication_approved":False}}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--aggregate-from-stdin",action="store_true")
    p.add_argument("--admission",type=Path, help="Exact before/after current catalog/count observations from an independently approved runner")
    a=p.parse_args(argv)
    if not a.aggregate_from_stdin:
        if a.admission:p.error("--admission is only for offline aggregate verification")
        print(json.dumps(plan(),sort_keys=True))
        return 0
    require(a.admission is not None, "Exact before/after edition admission required")
    with a.admission.open("rb") as file:
        raw=file.read(METADATA_MAX_BYTES+1)
    require(0<len(raw)<=METADATA_MAX_BYTES,"Offline admission byte cap")
    admission=json.loads(raw,object_pairs_hook=exact_json_keys)
    metadata_pair(admission)
    with (ROOT/"web/public-directory/nursing.json").open("rb") as file:
        directory=read_exact(file,DIRECTORY_SIZE,DIRECTORY_SIZE+2)
    directory_ids(directory,EXACT) # Validate exact local eligibility before reading input.
    receipt=qualify(read_exact(sys.stdin.buffer,SOURCE_SIZE,MAX_BODY_BYTES),directory,admission)
    print(json.dumps(receipt,sort_keys=True))
    return 0


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError,csv.Error):
        raise SystemExit("HOLD: source edition, admission, bytes or identity checks failed; no receipt and no retry") from None
