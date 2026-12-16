"""Private NYC incremental edition over the retained institutional evidence."""
from datetime import datetime, timezone
import io
import os
from urllib.parse import urlencode
from zipfile import ZipFile, ZIP_DEFLATED

from build_combined import require
from scripts import building_evidence_changes as review

gate, p, w = review.gate, review.p, review.w
ROOT = w.ROOT
SOURCE = "nyc-institutional-refresh.zip"
LINKED = "nyc-institutional-refresh.json"
TARGETS = ("FS-094", "FS-185", "FS-186", "FS-191", "FS-192")
PIN = w.city.digest(w.encode([gate.DIGEST, gate.DECISION, p.PIN, w.PIN, TARGETS]))
PAGE_LIMIT = 30_000


def anchor(env):
    proof = gate.policy()
    raw, _ = gate.history.replay(env, proof["source_sha256"], proof["receipt_sha256"])
    gate.validate(raw)
    return raw


def check_view(sid, view, rule, prior):
    if sid in review.CITY_RECORDS:
        w.metadata(sid, view, rule)
    else:
        p.verify_view(sid, view, rule)
    require(view["dataset"] == prior["dataset"] and view["rowsUpdatedAt"] >=
            int(datetime.fromisoformat(prior["rows_updated_utc"]).timestamp()), "older edition")


def request(sid, rule, chunk, offset):
    if sid not in review.CITY_RECORDS:
        return p.nyc.query(sid, chunk, offset, p.PAGE)
    numeric = next(f["dataTypeName"] for f in rule["fields"] if f["fieldName"] == "bin") == "number"
    values = ",".join(chunk if numeric else ["'" + k + "'" for k in chunk])
    return w.soql.query(sid, rule["selected"], offset, p.PAGE) + "&" + urlencode(
        {"$where": "bin in (" + values + ")"})


def select(sid, row, groups, verified):
    if sid in review.CITY_RECORDS:
        pair = w.property_key(row, sid)
        return pair if pair in groups else None
    pair = verified.get(p.key_value(row[p.nyc.KEY[sid]]))
    if pair and (sid != "FS-192" or p.key_value(row.get("bbl")) == pair.split("/")[1]):
        return pair
    return None


def stream(sid, rule, groups, read):
    seen = set()
    for index, chunk in enumerate(p.groups(sid, sorted(groups))):
        for offset in range(0, PAGE_LIMIT, p.PAGE):
            path = request(sid, rule, chunk, offset)
            name = f"{sid}/{index}-{offset}.json"
            raw = read(name, path)
            require(0 < len(raw) <= p.LIMIT, "page bytes")
            if sid in review.CITY_RECORDS:
                rows = w.check_rows(sid, raw, rule["selected"], len(w.decode(raw)), seen)
                require(all(p.key_value(r["bin"]) in chunk for r in rows), "building filter drift")
            else:
                rows = p.check(sid, raw, chunk, seen)
            require(len(rows) <= p.PAGE, "page count")
            yield rows, dict(name=name, sha256=w.city.digest(raw), rows=len(rows), url=w.city.ORIGIN+path)
            if len(rows) < p.PAGE:
                break
        else:
            raise ValueError("publisher scope exceeds reviewed pagination")
    require(seen, "empty publisher source")


def rules():
    return {**w.scope(), **p.scope()["datasets"]}


def build_archive(cohort):
    require("AZURE_STORAGE_KEY" not in os.environ, "no credentials during collection")
    doc, catalog = gate.validate(cohort), rules()
    out, manifest = io.BytesIO(), {}
    with ZipFile(out, "w", compression=ZIP_DEFLATED) as archive:
        def page(name, path):
            raw = w.city.download(path, p.LIMIT)
            archive.writestr(name, raw)
            return raw
        for sid in TARGETS:
            publisher = w.city if sid in review.CITY_RECORDS else p.nyc
            started = datetime.now(timezone.utc).isoformat()
            before = publisher.describe(sid)
            check_view(sid, before, catalog[sid], doc["sources"][sid])
            pages = [info for _, info in stream(sid, catalog[sid], doc["properties"], page)]
            after = publisher.describe(sid)
            require(all(after[k] == v for k, v in before.items() if k != "metadata_sha256"),
                    "publisher moved during collection")
            manifest[sid] = dict(view=before, end=after, pages=pages, started=started,
                                 finished=datetime.now(timezone.utc).isoformat())
            print("Checked", sid, len(pages), "pages", flush=True)
        archive.writestr("manifest.json", w.encode(dict(policy=PIN, parent=gate.DIGEST, sources=manifest)))
    return out.getvalue()


def reconcile(raw, cohort):
    doc, catalog = gate.validate(cohort), rules()
    groups = doc["properties"]
    verified = {k.split("/")[0]: k for k, v in groups.items() if v.get("FS-188")}
    require(len(verified) == doc["summary"]["verified_building_lots"], "ambiguous building")
    summary = dict(parent=gate.DIGEST, public_rows=0, public_serving=False, changes={})
    with ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        names = {x.filename for x in members}
        require(len(names) == len(members) and sum(x.file_size for x in members) <= 160_000_000
                and all(x.file_size <= p.LIMIT for x in members), "archive inventory")
        meta = w.decode(archive.read("manifest.json"))
        names.remove("manifest.json")
        require(meta["policy"] == PIN and meta["parent"] == gate.DIGEST and
                set(meta["sources"]) == set(TARGETS), "edition binding")

        def page(name, path):
            names.remove(name)
            return archive.read(name)

        for sid in TARGETS:
            info = meta["sources"][sid]
            view, rule, prior = info["view"], catalog[sid], doc["sources"][sid]
            check_view(sid, view, rule, prior)
            require(all(info["end"][k] == v for k,v in view.items() if k != "metadata_sha256")
                    and datetime.fromisoformat(info["started"]) <= datetime.fromisoformat(info["finished"]),
                    "unstable edition")
            fields = doc["columns"][sid][1:]
            require(set(fields) <= set(rule["selected"]), "field expansion")
            old, current, pages = list(review.prior_rows(doc, sid)), [], []
            for g in groups.values():
                g.pop(sid, None)
            for rows, fingerprint in stream(sid, rule, groups, page):
                pages.append(fingerprint)
                for row in rows:
                    k = select(sid, row, groups, verified)
                    if k:
                        values = review.projection.public_row(row, fields)
                        groups[k].setdefault(sid, []).append(values)
                        current.append((k, tuple(values[1:])))
            require(pages == info["pages"] and current, "page replay")
            changes = review.compare(old, current)
            changes["fields"] = (review.industrial_changes(old, current) if sid == "FS-185"
                                 else review.field_differences(sid, old, current))
            changes["epoch"] = view["rowsUpdatedAt"]
            changes["received"] = sum(x["rows"] for x in pages)
            summary["changes"][sid] = changes
            doc["summary"]["records"][sid] = len(current)
            prior.update(finished=info["finished"], pages=[x["sha256"] for x in pages],
                         rows_updated_utc=datetime.fromtimestamp(view["rowsUpdatedAt"], timezone.utc).isoformat())
            if "started" in prior:
                prior["started"] = info["started"]
        require(not names, "unreviewed member")
    doc["summary"]["properties_with_records"] = sum(bool(v) for v in groups.values())
    linked = w.encode(doc)
    require(len(linked) <= 12_000_000, "private projection size")
    summary.update(bytes=len(linked), census=doc["summary"])
    return linked, summary
