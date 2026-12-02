"""Bounded exact-edition CIA enforcement institutional candidate qualification.

Only page 1 of the previously qualified 101-observation listing. The subject
must be a complete, exact normalized institutional directory name preceding a
closed publisher title phrase. Name-only matches are candidates, never
verified identities. Do not emit titles, subject names, candidate identifiers,
narratives, URLs, amounts, or raw HTML. No Azure writes or public projection.
"""
import collections
import datetime
import hashlib
import json
import pathlib
import re
import urllib.error
import urllib.request

from scripts.probe_oig_cia_index import ContractError, NoRedirect
from scripts.probe_oig_cia_enforcement import (
    BASE, FILTER, LIMIT, META, MONTHS, TAG_RE, qualify,
)
from scripts.probe_oig_cia_institutional import (
    Cards, DIRECTORIES, directory_index, norm,
)

PIN = "c0c23cc342a51ad4604f18c58c0aa3ae861cf4dbb73e079af6aab2b283de326a"
SOURCE_BYTES = 73761
URL = BASE + "?" + FILTER
SUBJECT = re.compile(
    r"^(.{1,300}?) (Agreed to Pay|Pays) "
    r"\$[0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?(?= )", re.I
)
PERSON_MARKER = re.compile(
    r"(?:\b(?:Dr|Mr|Mrs|Ms)\.?\s|\b(?:MD|DO|DDS|DMD|NP|PA-C|PhD)\b|[;])",
    re.I,
)

def names_only(index):
    result = collections.defaultdict(set)
    for (name, _city, _state), candidates in index.items():
        result[name].update(candidates)
    return result

def subject_candidates(title, index):
    match = SUBJECT.match(title)
    if not match:
        return "unqualified_title_grammar", (), None
    subject, verb = match.groups()
    if PERSON_MARKER.search(subject):
        return "excluded_person_marker", (), None
    # No substring, fuzzy, comma-splitting, title-tail or corporate-family match.
    candidates = tuple(sorted(index.get(norm(subject), ())))
    if not candidates:
        return "no_exact_name_candidate", (), None
    if len(candidates) != 1:
        return "multiple_exact_name_candidates", (), None
    return "single_exact_name_candidate", candidates, (
        "agreed_to_pay" if verb.casefold() == "agreed to pay" else "pays"
    )

def project(raw, index, *, pin=PIN, expected_bytes=SOURCE_BYTES):
    if len(raw) != expected_bytes or hashlib.sha256(raw).hexdigest() != pin:
        raise ContractError("exact_edition_changed")
    baseline = qualify(raw, 1)
    if baseline["page_observations"] != 20:
        raise ContractError("page_scope")
    parser = Cards()
    parser.feed(raw.decode("utf-8", errors="strict"))
    parser.close()
    counts = collections.Counter()
    projection = []
    rows = 0
    for title_parts, body_parts in parser.cards:
        body = " ".join(" ".join(body_parts).split())
        matches = list(META.finditer(body))
        if not matches:
            continue
        if len(matches) != 1:
            raise ContractError("card_metadata_count")
        rows += 1
        title = " ".join(" ".join(title_parts).split())
        state, candidates, verb = subject_candidates(title, index)
        counts[state] += 1
        if state != "single_exact_name_candidate":
            continue
        month, day, year, labels = matches[0].groups()
        date = datetime.date(int(year), MONTHS[month[:3]], int(day))
        source, ccn = candidates[0]
        projection.append({
            "page": 1, "ordinal": rows,
            "source_date": date.isoformat(),
            "publisher_tags": TAG_RE.findall(labels),
            "title_verb_class": verb,
            "directory_source": source, "directory_ccn_candidate": ccn,
            "association": "single_exact_name_candidate_only",
        })
    if rows != 20 or sum(counts.values()) != rows or len(projection) != counts["single_exact_name_candidate"]:
        raise ContractError("card_reconciliation")
    payload = json.dumps(projection, sort_keys=True, separators=(",", ":")).encode("utf-8")
    # A digest and counts only, not a retained or distributable record pack.
    return {
        "status": "PASS_CANDIDATE_SCOPE_ONLY",
        "source_sha256": pin, "source_bytes": len(raw),
        "page_observations": rows, "classification_counts": dict(sorted(counts.items())),
        "in_memory_projection_rows": len(projection),
        "in_memory_projection_sha256": hashlib.sha256(payload).hexdigest(),
        "retained_rows": 0, "confirmed_provider_links": 0,
        "confirmed_property_links": 0, "azure_writes": 0,
        "public_promotion": False,
    }

def main():
    try:
        payloads = {s: pathlib.Path("web/public-directory", s + ".json").read_bytes() for s in DIRECTORIES}
        index, evidence = directory_index(payloads)
        opener = urllib.request.build_opener(NoRedirect())
        request = urllib.request.Request(URL, headers={"Accept": "text/html", "Accept-Encoding": "identity"})
        with opener.open(request, timeout=25) as response:
            if response.geturl() != URL or response.headers.get_content_type() != "text/html" or response.headers.get("Content-Encoding") not in (None, "identity"):
                raise ContractError("transport_contract")
            raw = response.read(LIMIT + 1)
        print(json.dumps({**project(raw, names_only(index)), "directory_evidence": evidence}, sort_keys=True))
    except urllib.error.HTTPError as exc:
        print(json.dumps({"status":"STOP","http_status":exc.code,"azure_writes":0}))
        return 1
    except (ContractError, urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"status":"STOP","reason":str(exc) if isinstance(exc, ContractError) else "institutional_contract_or_transport","azure_writes":0}))
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
