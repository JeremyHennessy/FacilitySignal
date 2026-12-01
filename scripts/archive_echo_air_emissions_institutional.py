"""Exact-edition ECHO combined emissions, locally screened to pinned FRS candidates.

One bounded full public download; no private identifiers sent to publisher.
Only pollutant-year-program observations, no program-system IDs, addresses,
persons, ownership, installation, exposure, risk or confirmed property claims.
"""
import argparse, csv, hashlib, io, json, os, re, sqlite3, tempfile, urllib.request, zipfile
from collections import Counter
from contextlib import closing
from decimal import Decimal, InvalidOperation
from pathlib import Path

from scripts.qualify_echo_air_emissions_header import URL, FIELDS, NoRedirect, require
from scripts.archive_acres_registry_membership import PARENT, restore_parent
from scripts import azure_source_archive as storage, azure_verified_extension as ext
import azure_national_archive as archive
from build_combined import sha, readonly, check_integrity

KEY = "epa-echo-air-emissions-institutional-history"
MEMBER = "POLL_RPT_COMBINED_EMISSIONS.csv"
SIZE = 196937624
COMPRESSED = 196937412
EXPANDED = 1155473278
CRC = 0x996ce9e3
VALIDATORS = {"ETag": '"bbd0798-66163aa497585"', "Last-Modified": "Sun, 29 Nov 2026 05:35:46 GMT"}
PREFIX_SHA = "89f721b59cb207304ca1af7b400155d866ce3f60b3ffb1a9127976e7684dcf14"
SUFFIX_SHA = "af4645a1e601fd3025715b9f05a85d279c2f934145082d67f097cf13f2f8dc94"
PROGRAMS = {"EIS", "E-GGRT", "TRIS", "CAMDBS"}
MAX_ROWS = 30000000
MAX_SELECTED = 500000
COLUMNS = ("source_ordinal", "registry_id", "reporting_year", "program", "pollutant",
           "annual_emission", "unit", "nei_type", "hap_voc_flag", "numeric_state",
           "year_state", "unit_state")
SELECT = "SELECT " + ",".join(COLUMNS) + " FROM emissions ORDER BY source_ordinal"

def request(opener, method):
    return opener.open(urllib.request.Request(URL, method=method, headers={
        "Accept-Encoding": "identity",
        "User-Agent": "FacilitySignal exact-edition public emissions projection"
    }), timeout=90)

def validate_transport(response):
    require(response.status == 200 and response.geturl() == URL, "ECHO transport identity")
    require(response.headers.get("Content-Encoding", "identity") == "identity", "ECHO content encoding")
    require({k: response.headers.get(k) for k in VALIDATORS} == VALIDATORS, "ECHO publisher edition changed")
    require(response.headers.get("Content-Length") in (None, str(SIZE)), "ECHO declared length changed")

def download(path):
    opener = urllib.request.build_opener(NoRedirect())
    def head():
        with request(opener, "HEAD") as response:
            validate_transport(response)
            require(response.headers.get("Content-Length") == str(SIZE), "ECHO HEAD length missing")
    head()
    h = hashlib.sha256()
    total = 0
    with request(opener, "GET") as response, path.open("xb") as out:
        validate_transport(response)
        while True:
            chunk = response.read(min(1024*1024, SIZE-total+1))
            if not chunk:
                break
            total += len(chunk)
            require(total <= SIZE, "ECHO compressed bound")
            h.update(chunk)
            out.write(chunk)
    require(total == SIZE, "ECHO compressed byte count")
    head()
    with path.open("rb") as f:
        require(hashlib.sha256(f.read(65536)).hexdigest() == PREFIX_SHA, "ECHO prefix identity")
        f.seek(-65557, 2)
        require(hashlib.sha256(f.read()).hexdigest() == SUFFIX_SHA, "ECHO directory identity")
    return h.hexdigest()

def checked_member(z):
    members = z.infolist()
    require(len(members) == 1, "ECHO member count")
    m = members[0]
    require(m.filename == MEMBER and m.compress_type == zipfile.ZIP_DEFLATED and
            m.flag_bits == 0 and m.CRC == CRC and m.file_size == EXPANDED and
            m.compress_size == COMPRESSED and m.header_offset == 0, "ECHO exact member contract")
    return m

def safe_literal(value, maxlen):
    return len(value) <= maxlen and (not value or value.isprintable()) and "@" not in value

def numeric_state(value):
    if value == "":
        return "missing"
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]{1,3})?", value):
        return "unqualified"
    try:
        n = Decimal(value)
    except InvalidOperation:
        return "unqualified"
    if not n.is_finite():
        return "unqualified"
    return "zero" if n == 0 else "negative" if n < 0 else "positive"

def year_state(value):
    if not value:
        return "missing"
    return "qualified_calendar_year" if re.fullmatch(r"[0-9]{4}", value) and 2008 <= int(value) <= 2026 else "unqualified"

def unit_state(program, unit):
    # Preserve native literal. Only explicitly documented spelling variants
    # qualify; unknown or missing tokens are not converted or aggregated.
    if not unit:
        return "missing"
    normalized = unit.casefold()
    if program == "E-GGRT":
        return "documented" if normalized in {"mtco2e/year", "mtco2e/yr"} else "unqualified"
    return "documented" if normalized in {"lb", "lbs", "pounds", "pound"} else "unqualified"

def row_digest(h, row):
    h.update(json.dumps(list(row), ensure_ascii=True, separators=(",", ":")).encode()+b"\n")

def create_schema(db):
    db.execute("""CREATE TABLE emissions (
        source_ordinal INTEGER PRIMARY KEY CHECK(source_ordinal>0),
        registry_id TEXT NOT NULL, reporting_year TEXT NOT NULL, program TEXT NOT NULL,
        pollutant TEXT NOT NULL, annual_emission TEXT NOT NULL, unit TEXT NOT NULL,
        nei_type TEXT NOT NULL, hap_voc_flag TEXT NOT NULL, numeric_state TEXT NOT NULL,
        year_state TEXT NOT NULL, unit_state TEXT NOT NULL)""")

def scan(reader, eligible, db):
    require(tuple(next(reader, ())) == FIELDS, "ECHO ordered CSV header drift")
    dispositions = Counter()
    numeric = Counter()
    years = Counter()
    units = Counter()
    programs = Counter()
    seen = set()
    h = hashlib.sha256()
    n = 0
    for n, fields in enumerate(reader, 1):
        require(n <= MAX_ROWS and len(fields) == len(FIELDS), "ECHO CSV row bound or width")
        rid = fields[1]
        if not re.fullmatch(r"[0-9]{12}", rid):
            dispositions["invalid_or_missing_registry"] += 1
            continue
        if rid not in eligible:
            dispositions["outside_pinned_registry"] += 1
            continue
        year, _, program, _private_omitted, pollutant, value, unit, category, flag = fields
        if program not in PROGRAMS:
            dispositions["matched_unqualified_program"] += 1
            continue
        # Allow only publisher-defined scalar fields, never program-system IDs.
        # Unqualified free-text numeric/year values are not retained.
        ns, ys, us = numeric_state(value), year_state(year), unit_state(program, unit)
        if (ns == "unqualified" or ys == "unqualified" or not all(
            safe_literal(v, m) for v, m in ((year, 4), (pollutant,100), (value,100),
                                           (unit,15), (category,10), (flag,20)))):
            dispositions["matched_unqualified_or_unsafe_scalar"] += 1
            continue
        row = (n, rid, year, program, pollutant, value, unit, category, flag, ns, ys, us)
        dispositions["retained"] += 1
        require(dispositions["retained"] <= MAX_SELECTED, "ECHO selected row bound")
        db.execute("INSERT INTO emissions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",row)
        row_digest(h, row)
        seen.add(rid)
        numeric[ns] += 1
        years[ys] += 1
        units[us] += 1
        programs[program] += 1
    require(n > 0 and sum(dispositions.values()) == n, "ECHO screened row reconciliation")
    db.commit()
    return {"source_rows_screened": n, "dispositions": dict(dispositions),
            "stored_rows": dispositions["retained"], "distinct_matched_registry_keys":len(seen),
            "numeric_states":dict(numeric), "year_states":dict(years), "unit_states":dict(units),
            "program_counts":dict(programs), "selected_stream_sha256":h.hexdigest(),
            "parent_registry_keys":len(eligible),"confirmed_property_links":0,
            "confirmed_risk_or_exposure":0,"public_promotion":False,
            "scope":"Exact FRS ID candidate overlap; native annual facility-program-pollutant observations, no cross-program totals, no installed equipment or current compliance inference."}

def recover(path, summary, eligible):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")} == {"emissions"}, "ECHO recovery tables")
        require(tuple(r[1] for r in db.execute("PRAGMA table_info(emissions)")) == COLUMNS, "ECHO recovery columns")
        h=hashlib.sha256()
        n=0
        seen=set()
        numeric,years,units,programs=Counter(),Counter(),Counter(),Counter()
        for row in db.execute(SELECT):
            n+=1
            require(row[1] in eligible and row[3] in PROGRAMS, "ECHO recovered membership")
            require((numeric_state(row[5]),year_state(row[2]),unit_state(row[3],row[6]))==row[9:12],"ECHO recovered domain")
            row_digest(h,row)
            seen.add(row[1]); numeric[row[9]]+=1; years[row[10]]+=1; units[row[11]]+=1; programs[row[3]]+=1
        require(n==summary["stored_rows"] and len(seen)==summary["distinct_matched_registry_keys"] and
                h.hexdigest()==summary["selected_stream_sha256"] and dict(numeric)==summary["numeric_states"] and
                dict(years)==summary["year_states"] and dict(units)==summary["unit_states"] and
                dict(programs)==summary["program_counts"],"ECHO recovery reconciliation")
        return n

def run(store,national,root):
    eligible,parent_receipt=restore_parent(store,national,root)
    require(len(eligible)==420,"ECHO parent exact cardinality")
    print("FACILITYSIGNAL_ECHO_STAGE parent_restore_pass",flush=True)
    raw=root/"publisher.zip"
    raw_sha=download(raw)
    print("FACILITYSIGNAL_ECHO_STAGE exact_download_pass",flush=True)
    dbpath=root/"projection.sqlite3"
    with zipfile.ZipFile(raw) as z, closing(sqlite3.connect(dbpath)) as db:
        member=checked_member(z)
        create_schema(db)
        with z.open(member) as data, io.TextIOWrapper(data, encoding="utf-8-sig", newline="") as decoded:
            # Reading to EOF checks member CRC; exact expanded size is pinned.
            summary=scan(csv.reader(decoded, strict=True),eligible,db)
        check_integrity(db)
    require(recover(dbpath,summary,eligible)==summary["stored_rows"],"ECHO local recovery")
    if not summary["stored_rows"]:
        ext.unchanged(store,national)
        return {"status":"PASS_NO_MATCH","summary":summary,"archive_written":False}
    identity={"url":URL,"source_archive_sha256":raw_sha,"source_archive_bytes":SIZE,
              "member":MEMBER,"expanded_bytes":EXPANDED,"crc32":f"{CRC:08x}",
              "validators":VALIDATORS,"header_fields":list(FIELDS),"parent_source_sha256":PARENT,
              "parent_receipt_sha256":parent_receipt,"projector_version":1}
    digest=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    source={"kind":"epa_echo_air_emissions_institutional_history","sha256":digest,"identity":identity,
            "documentation":"https://echo.epa.gov/tools/data-downloads/air-emissions-download-summary"}
    rec=storage.existing(store,KEY,digest)
    if rec:
        require(rec["publisher"]==source and rec["summary"]==summary,"ECHO prior receipt mismatch")
    else:
        rec=storage.publish(store,KEY,source,dbpath,{"publisher":source,"summary":summary,
            "projection_sha256":sha(dbpath),"projection_bytes":dbpath.stat().st_size,
            "reuse_review":"pending","public_promotion":False},root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for f in rec["files"]:
        ext.fetch_verified(store,rec["payload_prefix"]+"/"+f["path"],f,restored/f["path"])
    audit=json.loads((restored/"audit.json").read_text()); rdb=restored/"projection.sqlite3"
    require(audit["publisher"]==source and audit["summary"]==summary and
            audit["projection_sha256"]==sha(rdb),"ECHO restored audit mismatch")
    count=recover(rdb,summary,eligible)
    ext.unchanged(store,national)
    return {"status":"PASS","receipt":rec,"independent_restore":{"status":"PASS",
            "checksum_files":2,"restored_rows":count,"sqlite_integrity":"passed","public_promotion":False}}

def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",required=True,type=Path);a=p.parse_args()
    require(not a.receipt.exists(),"ECHO receipt exists");archive.run_key(os.environ);os.umask(0o077)
    store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="echo-emissions-") as d:
            result=run(store,national,Path(d))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_ECHO_PRIVATE_VERIFIED",json.dumps(result,sort_keys=True))
    except Exception as e:
        # Do not print CSV values, private IDs, credentials or transport URLs.
        print("FACILITYSIGNAL_ECHO_PRIVATE_FAILED",type(e).__name__,getattr(e,"code",None),
              str(e) if isinstance(e,ValueError) and str(e).startswith("ECHO ") else "",flush=True)
        raise SystemExit(1) from None
    finally:
        store.close()

if __name__=="__main__":
    main()
