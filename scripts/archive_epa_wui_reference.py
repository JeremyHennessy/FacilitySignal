"""Acquire the published 2019 EPA WUI aggregate reference; never retain site data."""
import argparse
import hashlib
import io
import json
import os
import re
import tempfile
import urllib.request
from contextlib import closing
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = ROOT / "research/epa_portfolio_manager_wui_2019_cand_20261130.json"
KEY = "epa-portfolio-manager-wui-2019-aggregate"
URL = "https://www.energystar.gov/sites/default/files/tools/National%20WUI%20Technical%20Reference%202023_0719b.pdf"
MAX_BYTES = 5_000_000
QUALIFIED_SHA256 = "c21c5114e2eb99ffef8153e38f5f1a9d6f9b1fe7f1b318be501a661834d5d8b6"
QUALIFIED_BYTES = 632734
LABELS = (
    ("Hospital (General Medical &", "Hotel", "Gal/hospital bed/year"),
    ("Medical Offices (includes Urgent", "Multifamily", None),
    ("Senior Living Community", "Supermarket", "Gal/resident/year"),
)

def require(ok, message):
    if not ok:
        raise ValueError(message)

def normalize(text):
    return " ".join(text.split())

def verify_text(methodology, values, candidate):
    method, table = normalize(methodology), normalize(values)
    require("calendar year 2019" in method and "verified by EPA" in method
            and "not be interpreted as being statistically representative" in method,
            "WUI methodology differs")
    require("June 2023" in table and "WUI" in table and "Percentile" in table
            and "Number of" in table and "Observations" in table,
            "WUI table identity differs")
    require(candidate["source_url"] == URL and candidate["reporting_year"] == 2019
            and candidate["release_month"] == "2023-06" and candidate["percentile_order"] == [5,25,50,75,95]
            and len(candidate["rows"]) == 3, "WUI candidate scope differs")
    for row, (label, next_label, unit) in zip(candidate["rows"], LABELS):
        require(table.count(label) == 1, "WUI property label differs")
        segment = table.split(label, 1)[1].split(next_label, 1)
        require(len(segment) == 2, "WUI row boundary differs")
        # Numeric tokens must be exactly one observation count, five percentiles,
        # and (when applicable) a separately reported operating median.
        numbers = [Decimal(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", segment[0])]
        wanted = [Decimal(row["observations"]), *[Decimal(str(v)) for v in row["area_intensity"]]]
        if unit:
            require(row["operating_median"] is not None and unit in segment[0], "WUI operating unit differs")
            wanted.append(Decimal(row["operating_median"]["value"]))
        else:
            require(row["operating_median"] is None and "N/A" in segment[0], "WUI missing metric differs")
        require(numbers == wanted, "WUI row numerical values differ")
    return {"aggregate_rows":1, "source_rows_screened":3, "reference_rows":candidate["rows"],
            "grain":candidate["grain"], "area_intensity_unit":candidate["area_intensity_unit"],
            "percentile_order":candidate["percentile_order"], "limits":candidate["limits"],
            "site_or_system_rows_retained":0, "raw_pdf_retained":False, "public_promotion":False}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("WUI unexpected redirect")

def acquire(candidate):
    from pypdf import PdfReader
    request = urllib.request.Request(URL, headers={"Accept":"application/pdf","User-Agent":"FacilitySignal source qualification"})
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=60) as response:
        require(response.status == 200 and response.geturl() == URL, "WUI publisher response identity")
        require(response.headers.get_content_type() == "application/pdf", "WUI publisher media type")
        raw = response.read(MAX_BYTES+1)
        require(0 < len(raw) <= MAX_BYTES and raw.startswith(b"%PDF-"), "WUI PDF byte bound")
        length = response.headers.get("Content-Length")
        require(length is None or int(length) == len(raw), "WUI response length differs")
    require(len(raw) == QUALIFIED_BYTES and hashlib.sha256(raw).hexdigest() == QUALIFIED_SHA256,
            "WUI exact qualified publisher edition changed")
    reader = PdfReader(io.BytesIO(raw))
    require(not reader.is_encrypted and len(reader.pages) == 3, "WUI PDF page scope")
    summary = verify_text(reader.pages[1].extract_text(), reader.pages[2].extract_text(), candidate)
    meta = {"kind":"epa_portfolio_manager_2019_wui_reference_aggregate","url":URL,
            "sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),
            "release_month":"2023-06","reporting_year":2019,"pages":3}
    return meta, summary

def recover(path, summary):
    from build_combined import readonly, check_integrity
    with closing(readonly(path)) as db:
        check_integrity(db)
        rows = db.execute("SELECT id,summary_json FROM aggregate_evidence").fetchall()
        require(len(rows)==1 and rows[0][0]==1 and json.loads(rows[0][1])==summary, "WUI recovery mismatch")

def archive(candidate, root):
    import azure_national_archive as a
    from build_combined import sha
    from scripts import azure_source_archive as storage, azure_verified_extension as ext
    from scripts import audit_azure_archive_inventory as inv
    from scripts.archive_environment_state import write_aggregate
    a.run_key(os.environ)
    store = storage.SourceAzure(os.environ)
    try:
        national = storage.national_manifest(store)
        ledger = json.loads(inv.LEDGER.read_text())
        inv.totals(ledger)
        pins = [p for p in ledger["receipts"] if p["key"]==KEY]
        require(len(pins)<=1, "WUI multiple pinned editions")
        if pins:
            rec = storage.existing(store, KEY, pins[0]["source_sha256"])
            require(rec is not None, "WUI pinned receipt missing")
            inv.source_matches(rec,pins[0],national)
            require(rec["source_sha256"] == QUALIFIED_SHA256 and rec["publisher"]["bytes"] == QUALIFIED_BYTES,
                    "WUI pinned publisher edition differs")
            downloads = 0
            created = False
        else:
            meta, summary = acquire(candidate)
            downloads = 1
            rec = storage.existing(store, KEY, meta["sha256"])
            created = rec is None
            if created:
                out = root/"projection.sqlite3"
                write_aggregate(out,summary)
                audit = {"publisher":meta,"summary":summary,"projection_sha256":sha(out),
                         "projection_bytes":out.stat().st_size,"reuse_review":"pending","public_promotion":False}
                rec = storage.publish(store,KEY,meta,out,audit,root,national)
            require(rec["publisher"]==meta and rec["summary"]==summary, "WUI prior receipt differs")
        recovered = root/"recovered"
        recovered.mkdir(mode=0o700)
        for f in rec["files"]:
            ext.fetch_verified(store, rec["payload_prefix"]+"/"+f["path"], f, recovered/f["path"])
        audit = json.loads((recovered/"audit.json").read_text())
        require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"]
                and audit["projection_sha256"]==sha(recovered/"projection.sqlite3"), "WUI recovery receipt differs")
        recover(recovered/"projection.sqlite3", rec["summary"])
        ext.unchanged(store,national)
        return {"status":"PASS","receipt":rec,"checksum_files":2,"publisher_downloads":downloads,
                "archive_created":created,"public_promotion":False}
    finally:
        store.close()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--qualify-only", action="store_true")
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    require(not args.receipt.exists(), "receipt exists")
    candidate = json.loads(CANDIDATE.read_text())
    os.umask(0o077)
    if args.qualify_only:
        meta, summary = acquire(candidate)
        result = {"status":"PASS","publisher":meta,"summary":summary,"public_promotion":False}
    else:
        with tempfile.TemporaryDirectory(prefix="facilitysignal-wui-") as tmp:
            result = archive(candidate, Path(tmp))
    with args.receipt.open("x") as f:
        json.dump(result,f,sort_keys=True)
    print("FACILITYSIGNAL_WUI_VERIFIED "+json.dumps(result,sort_keys=True),flush=True)

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # No response bodies, credentials or arbitrary exception details in CI logs.
        print("FACILITYSIGNAL_WUI_FAILED",type(exc).__name__,
              str(exc) if type(exc) is ValueError and str(exc).startswith("WUI ") else "",flush=True)
        raise SystemExit(1) from None
