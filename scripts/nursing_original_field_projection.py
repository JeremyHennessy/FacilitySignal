"""Private edition-pinned reader for recovered nursing original fields.

No network, public route, file output or publication. Requires the previously
qualified companion and context sidecar; this is not an admission gate.
"""
import csv
import io
import json

from scripts.verify_nursing_original_indicator_candidate import (
    BASE, BASE_PIN, FIELDS, MEMBERS, ROOT, demand, digest, verify_candidate_manifest,
)
from scripts.qualify_nursing_original_context_reuse import (
    DIRECTORY_PIN, context, verify_context_sidecar,
)


def pinned_json(path, pin):
    raw = path.read_bytes()
    demand(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "pinned shard changed")
    return json.loads(raw)


def omitted_fields(provider, positions, family, literal):
    """Return source column order; preserve explicit blank and independent flags."""
    demand(family in MEMBERS, "unknown citation family")
    demand(type(literal) is list and len(literal) == 7, "invalid companion row")
    ordinal, cycle, *flags = literal
    demand(type(ordinal) is int and 1 <= ordinal <= MEMBERS[family][2], "invalid original ordinal")
    demand(cycle in ("1", "2", "3") and all(x in ("Y", "N") for x in flags), "invalid source literals")
    c = context(provider, positions, family, ordinal)
    version = "Survey Footnote" if family == "health_citations" else "Tag Version"
    return {
        "Provider Address": c["Provider Address"], "City/Town": c["City/Town"],
        "ZIP Code": c["ZIP Code"], version: c[version],
        **dict(zip(FIELDS, literal[1:])),
        "Location": c["Location"], "Processing Date": c["Processing Date"],
    }


class OriginalFieldProjection:
    """Read only the selected provider/family from the pinned October edition."""

    def __init__(self, candidate, sidecar):
        self.candidate = candidate
        raw = (BASE / "manifest.json").read_bytes()
        demand(digest(raw) == BASE_PIN, "base manifest changed")
        self.base = json.loads(raw)
        companion = (candidate / "manifest.json").read_bytes()
        self.manifest = verify_candidate_manifest(companion)
        self.context = verify_context_sidecar(sidecar.read_bytes())
        directory = (ROOT / "web/public-directory/nursing.json").read_bytes()
        demand(digest(directory) == DIRECTORY_PIN == self.base["directory_sha256"]
               == self.manifest["directory_sha256"] == self.context["directory_sha256"],
               "directory edition changed")
        demand(self.base["release"] == self.manifest["edition"] == self.context["release"]
               == "2026-10-28" and self.manifest["base_pack_sha256"] == BASE_PIN
               and self.manifest["published"] is False
               and self.manifest["original_fields"] == ["source_ordinal", *FIELDS]
               and self.context["priority_companion_sha256"] == digest(companion),
               "companion lineage changed")
        self.providers = {r["ccn"]: r for r in json.loads(directory)["records"]}
        demand(len(self.providers) == self.base["provider_records"], "directory coverage")
        self.positions = frozenset(self.context["health_survey_footnote_ordinals"])

    def rows(self, bucket, ccn, family):
        demand(family in MEMBERS and bucket in self.manifest["shards"]
               and bucket in self.base["shards"] and ccn in self.providers, "unknown source scope")
        original = pinned_json(BASE / "shards" / (bucket + ".json"), self.base["shards"][bucket])
        companion = pinned_json(self.candidate / "shards" / (bucket + ".json"),
                                self.manifest["shards"][bucket])
        demand(original["bucket"] == companion["bucket"] == bucket
               and original["release"] == companion["edition"] == "2026-10-28"
               and set(original["records"]) == set(companion["records"])
               and ccn in original["records"], "shard scope changed")
        base_rows = original["records"][ccn][family]
        literals = companion["records"][ccn][family]
        demand(len(base_rows) == len(literals), "row position mismatch")
        result, seen = [], set()
        for position, literal in enumerate(literals, 1):
            fields = omitted_fields(self.providers[ccn], self.positions, family, literal)
            ordinal = literal[0]
            demand(ordinal not in seen, "duplicate original ordinal")
            seen.add(ordinal)
            result.append({"canonical_position": position, "source_ordinal": ordinal, "fields": fields})
        return result

    def select_indicators(self, bucket, ccn, family, criteria):
        """Private, source-exact filter for the six closed-domain priority fields.

        All supplied conditions apply independently (AND). Omitted conditions
        are unconstrained, not negative. No context field, free text or public
        admission is implied by this projection.
        """
        demand(type(criteria) is dict, "indicator criteria must be a mapping")
        for key, value in criteria.items():
            demand(key in FIELDS and type(value) is str and
                   value in (("1", "2", "3") if key == FIELDS[0] else ("Y", "N")),
                   "unsupported indicator criterion")
        rows = self.rows(bucket, ccn, family)
        return {
            "edition": self.manifest["edition"],
            "base_pack_sha256": self.manifest["base_pack_sha256"],
            "companion_manifest_sha256": self.context["priority_companion_sha256"],
            "family": family,
            "ccn": ccn,
            "fields": list(FIELDS),
            "criteria": {key: criteria[key] for key in FIELDS if key in criteria},
            "rows": [
                {"canonical_position": item["canonical_position"],
                 "source_ordinal": item["source_ordinal"],
                 "values": [item["fields"][key] for key in FIELDS]}
                for item in rows
                if all(item["fields"][key] == value for key, value in criteria.items())
            ],
            "publication_authorized": False,
        }

    def export_indicators_csv(self, bucket, ccn, family, criteria):
        """Private in-memory evidence export, not a public delivery or file writer.

        Return scope even for an empty result. Every emitted row retains the
        two distinct positions, source member hash and exact edition/pack pins.
        Only the previously selected closed-domain indicator values are exposed.
        """
        selection = self.select_indicators(bucket, ccn, family, criteria)
        dataset = {"health_citations": "r5ix-sfxw", "fire_citations": "ifjz-ge4w"}[family]
        scope = {
            "dataset": dataset,
            "source_sha256": MEMBERS[family][1],
            "edition": selection["edition"],
            "base_pack_sha256": selection["base_pack_sha256"],
            "companion_manifest_sha256": selection["companion_manifest_sha256"],
            "bucket": bucket,
            "ccn": ccn,
            "family": family,
            "criteria": selection["criteria"],
        }
        columns = list(scope)
        scope_values = [scope[k] if k != "criteria" else
                        json.dumps(scope[k], ensure_ascii=False, separators=(",", ":"))
                        for k in columns]
        out = io.StringIO(newline="")
        writer = csv.writer(out, lineterminator="\r\n")
        writer.writerow([*columns, "canonical_position", "source_ordinal", *FIELDS])
        for row in selection["rows"]:
            writer.writerow([*scope_values, row["canonical_position"],
                             row["source_ordinal"], *row["values"]])
        return {"scope": scope, "row_count": len(selection["rows"]),
                "csv_bytes": out.getvalue().encode("utf-8"),
                "publication_authorized": False}
