"""Bounded aggregate diagnostic of PA published building-plan approvals; no row retention."""
import hashlib
import json
import re
from collections import Counter
from datetime import date
from html.parser import HTMLParser
from urllib.request import Request, urlopen

URL = "https://apps.health.pa.gov/facbuilding/default.aspx"
MAX_BYTES = 8 * 1024 * 1024
TITLE = "Approved Health Care Facility Building Construction Plans"
SCOPE = "This is a listing of approved plans for the past 12 months."
HEADER = re.compile(r"\bFacID\s*:\s*([0-9]+(?:-[0-9]+)+)\s*\|\s*FacType\s*:\s*", re.I)
MARKER = re.compile(r"(?<!\S)([0-9]{1,3})\s+([0-9]{2}/[0-9]{2}/[0-9]{4})(?=\s|$)")
TYPES = ("Ambulatory Surgical Facility", "Nursing Home", "Hospital", "Hospice", "ASF")
TOPICS = {
    "ct_imaging": r"\b(?:CT (?:scanner|equipment|imaging|simulator)|computed tomography)\b",
    "mri": r"\b(?:MRI|magnetic resonance imaging)\b",
    "linear_accelerator": r"\b(?:linear accelerator|LINAC)\b",
    "sterilization": r"\b(?:steriliz(?:er|ers|ation)|autoclaves?)\b",
    "operating_rooms": r"\b(?:operating rooms?|surgery rooms?)\b",
    "elevators": r"\belevators?\b",
    "hvac": r"\b(?:HVAC|air handl(?:er|ers|ing units?)|AHU)\b",
    "boilers": r"\bboilers?\b",
    "chillers": r"\bchillers?\b",
    "cooling_towers": r"\bcooling towers?\b",
    "water_heating": r"\b(?:water heaters?|water heating)\b",
    "construction": r"\b(?:construction|construct|addition|renovation|renovate)\b",
}

def require(condition, message):
    if not condition:
        raise ValueError(message)

class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1
        elif not self.hidden and tag in {"br", "p", "td", "tr", "div", "h1", "h2", "li"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.hidden:
            self.hidden -= 1
        elif not self.hidden and tag in {"p", "td", "tr", "div", "h1", "h2", "li"}:
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)

def qualify(raw):
    require(0 < len(raw) <= MAX_BYTES, "publisher byte bound")
    parser = Text()
    parser.feed(raw.decode("utf-8-sig", errors="strict"))
    parser.close()
    page = " ".join("".join(parser.parts).split())
    require(page.count(TITLE) == 1 and page.count(SCOPE) == 1, "source title/scope drift")
    start = page.index(SCOPE) + len(SCOPE)
    footer = re.search(r"\bJOSH SHAPIRO,\s*Governor\b", page[start:], re.I)
    require(footer is not None, "source footer not found")
    region = page[start:start + footer.start()]
    headers = list(HEADER.finditer(region))
    if not 0 < len(headers) <= 3000:
        # Shape-only diagnostic: no raw source text, native IDs, descriptions or names.
        loose = list(re.finditer(r"FacID\s*:\s*[0-9]+(?:-[0-9]+)+\s*([|¦│/;,\-]?)\s*FacType\s*:", region, re.I))
        print(json.dumps({"status": "HEADER_SHAPE_DIAGNOSTIC",
                          "response_bytes": len(raw), "response_sha256": hashlib.sha256(raw).hexdigest(),
                          "strict_headers": len(headers),
                          "region_facid_labels": len(re.findall(r"FacID\s*:", region, re.I)),
                          "page_facid_labels": len(re.findall(r"FacID\s*:", page, re.I)),
                          "region_factype_labels": len(re.findall(r"FacType\s*:", region, re.I)),
                          "loose_separator_counts": dict(Counter(m.group(1) or "none" for m in loose)),
                          "region_numeric_id_shapes": len(re.findall(r"FacID\s*:\s*[0-9]+(?:-[0-9]+)+", region, re.I)),
                          "region_date_markers": len(list(MARKER.finditer(region))),
                          "region_characters": len(region)}, sort_keys=True))
    require(0 < len(headers) <= 3000, "header count outside bounds")
    require(len(re.findall(r"\bFacID\s*:", region, re.I)) == len(headers), "unparsed header marker")
    all_keys, counts, topics, dates = set(), Counter(), Counter(), []
    excluded = no_markers = sequence_anomalies = repeated_headers = total = 0
    for i, header in enumerate(headers):
        key = header.group(1)
        repeated_headers += key in all_keys
        all_keys.add(key)
        end = headers[i+1].start() if i+1 < len(headers) else len(region)
        segment = region[header.end():end].strip()
        typ = next((t for t in TYPES if segment.startswith(t + " ")), None)
        marks = list(MARKER.finditer(segment))
        if not marks:
            no_markers += 1
        total += len(marks)
        require(total <= 10000, "approval marker count outside bounds")
        ordinals = [int(m.group(1)) for m in marks]
        if ordinals != list(range(1, len(marks)+1)):
            sequence_anomalies += 1
        if typ is None:
            excluded += len(marks)
            continue
        counts[typ] += len(marks)
        for j, m in enumerate(marks):
            month, day, year = map(int, m.group(2).split("/"))
            require(2000 <= year <= 2100, "date year outside bound")
            try:
                d = date(year, month, day)
            except ValueError:
                raise ValueError("invalid date marker") from None
            dates.append(d)
            description = segment[m.end():marks[j+1].start() if j+1 < len(marks) else len(segment)]
            for topic, pattern in TOPICS.items():
                if re.search(pattern, description, re.I):
                    topics[topic] += 1
    require(sum(counts.values()) > 0 and sum(counts.values()) + excluded == total, "marker reconciliation")
    return {
        "status": "AGGREGATE_DIAGNOSTIC_PASS", "source": URL,
        "response_bytes": len(raw), "response_sha256": hashlib.sha256(raw).hexdigest(),
        "header_occurrences": len(headers), "distinct_native_id_literals": len(all_keys),
        "repeated_header_id_excess": repeated_headers, "headers_without_date_markers": no_markers,
        "headers_with_nonconsecutive_marker_ordinals": sequence_anomalies,
        "date_marker_occurrences": total, "selected_type_marker_counts": dict(counts),
        "excluded_type_markers": excluded, "selected_date_min": min(dates).isoformat(),
        "selected_date_max": max(dates).isoformat(), "broad_topic_marker_counts": dict(topics),
        "retained_rows": 0, "azure_writes": 0, "property_links": 0,
        "limitation": "Flattened-text marker diagnostic, not record qualification. Last marker segment can contain next heading text. Topics overlap and are not equipment quantities, distinct projects, installation or current status. No descriptions, addresses or IDs emitted."
    }

def main():
    with urlopen(Request(URL, headers={"User-Agent": "FacilitySignal institutional source qualification"}), timeout=30) as r:
        require(r.geturl() == URL, "unexpected redirect")
        require(r.headers.get_content_type() == "text/html", "unexpected content type")
        raw = r.read(MAX_BYTES + 1)
    print(json.dumps(qualify(raw), sort_keys=True))

if __name__ == "__main__":
    main()
