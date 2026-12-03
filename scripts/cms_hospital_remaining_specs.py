"""Exact remaining November 12 CMS catalog scopes from verified publisher contracts.

New scopes are deliberately separate from the immutable six-source CATALOG_SPECS.
VHA identifiers are not Medicare CCN joins; CJR has no reported state. Birthing
Friendly geocodes are reported points, not verified physical-property identities.
"""
import json
from pathlib import Path
from scripts.qualify_cms_hospital_remaining_contracts import pins as distribution_pins

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "research/cms_hospital_remaining_catalog_contract_receipts_20261203.json"
RELEASE = "2026-11-12"
LIMIT = ("Publisher-reported CMS current source observations; preserve distinct reporting "
         "grains, source literals, missingness, dates, and exact source ordinals. VHA "
         "identity remains source-specific; reported geocodes do not confirm properties. "
         "CJR provider ID without state is not a confirmed provider association. "
         "Spending rows are aggregate claim-type/episode measures, not individual claims "
         "or patients. Do not sum repeated denominators, infer current compliance, or "
         "promote private data. Institutional telephone presence only; private archive.")

# Explicit allowlist, not dynamic publisher-controlled routing.
SOURCES = {
    "remaining-vha-behavioral": ("6qxe-iqz8", "VHA provider/condition/behavioral measure source observation"),
    "remaining-maternal-national": ("anxg-51lp", "national maternal measure benchmark observation"),
    "remaining-maternal-state": ("by6q-6tc4", "state maternal measure benchmark observation"),
    "remaining-birthing-map": ("hbf-map", "publisher-reported birthing-friendly address/geocode observation"),
    "remaining-psi-precision": ("muwa-iene", "hospital patient safety indicator measure/period precision observation"),
    "remaining-spending-claim": ("nrth-mfg3", "hospital episode spending claim-type/period aggregate observation"),
    "remaining-vha-timely": ("ptds-r8im", "VHA provider/condition/timely measure source observation"),
    "remaining-ipf-national": ("s5xg-sys6", "national IPF quality benchmark row; distinct measure periods"),
    "remaining-cjr-provider": ("tqkv-mgxq", "CJR provider quality reporting row; distinct measure periods"),
    "remaining-vha-provider": ("uyx4-5s7f", "VHA provider characteristics and publisher rating observation"),
    "remaining-reh-imaging-national": ("zt3q-3e1z", "national rural emergency hospital imaging benchmark observation"),
}
VHA = frozenset(("remaining-vha-behavioral", "remaining-vha-timely", "remaining-vha-provider"))
DIRECTORY_CANDIDATE = frozenset(("remaining-psi-precision", "remaining-spending-claim"))

def proof():
    # This module is also imported by the trusted existing archive reader.
    p = json.loads(PIN.read_bytes())
    d = distribution_pins()
    expected = {v[0] for v in SOURCES.values()}
    if not (p["format_version"] == 1 and p["status"] == "PASS"
            and p["qualification_run"] == 47102194601 and p["regression_run"] == 47102193801
            and p["artifact_zip_sha256_independently_verified"] is True
            and p["source_edition"] == RELEASE and p["source_count"] == 11
            and set(p["datasets"]) == expected == set(d)):
        raise ValueError("remaining source qualification receipt")
    for ident, c in p["datasets"].items():
        meta = dict(d[ident])
        del meta["title"]
        if not (c["dataset_id"] == ident and c["source_metadata"] == meta
                and c["status"] == "PASS" and c["csv_data_rows_read"] == 0
                and c["full_csv_acquired"] is False and c["public_promotion"] is False
                and c["azure_writes"] == 0 and c["header_columns"] == len(c["header_fields"])
                and len(set(c["header_fields"])) == c["header_columns"]
                and type(c["publisher_api_count"]) is int and c["publisher_api_count"] > 0):
            raise ValueError("remaining source contract mismatch")
    if sum(c["publisher_api_count"] for c in p["datasets"].values()) != 121933 or sum(c["header_columns"] for c in p["datasets"].values()) != 172:
        raise ValueError("remaining source population mismatch")
    return p["datasets"]

CONTRACTS = proof()
REMAINING_SPECS = {
    k: ("cms-" + k + "-" + RELEASE, ident, tuple(CONTRACTS[ident]["header_fields"]),
        CONTRACTS[ident]["publisher_api_count"], grain)
    for k, (ident, grain) in SOURCES.items()
}

def unit(field, default):
    if field in ("lat", "lon"):
        return "publisher-reported coordinate literal; precision and site identity not established"
    if field.startswith("Avg Spndg Per EP"):
        return "publisher average spending per episode literal; unit definition qualification required"
    if field.startswith("Percent of Spndg"):
        return "publisher spending proportion literal; denominator and scale qualification required"
    if field.endswith("Date"):
        return "publisher date literal"
    if field.endswith("Footnote"):
        return "publisher footnote literal"
    if field.endswith("%") or field.endswith("Top 10%"):
        return "publisher measure-specific percent literal"
    if "Rate" in field or "Percentile" in field or field.endswith((" Num", " Den", "# IPFs Worse", "# IPFs Same", "# IPFs Better", "# IPFs Too Few")):
        return "publisher measure-specific literal; definition qualification required"
    return default
