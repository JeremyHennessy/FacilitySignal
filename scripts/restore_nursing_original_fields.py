"""Restore exact October CMS citation flags from the existing private national snapshot.

The ordered row evidence and every published literal must agree with the original
CSV files previously checked from the supplied archive. A row mismatch, a changed
order or any disagreement with either full source file disqualifies the entire
result. No current-edition substitution, CMS request or public output.
"""
from collections import defaultdict
from contextlib import closing
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from build_combined import readonly, require, sha
from facilitysignal import clean_key
from scripts import build_nursing_original_indicator_candidate as builder
from scripts import verify_nursing_original_indicator_candidate as pins
from scripts import qualify_nursing_original_context_reuse as context
from scripts import reconstruct_nursing_citation_members as source
from scripts import nursing_original_field_projection as reader

# The provider dictionary fixes the six non-identifying indicator domains.
# Enumerate all allowed states. The full row evidence, not frequency, determines the result.
def domain(family):
    require(family in pins.MEMBERS, "citation family")
    return tuple((cycle,*indicators,note) for note in
                 (("", "29") if family=="health_citations" else ("New",))
                 for indicators in product("YN","NY","NY","NY","NY")
                 for cycle in ("1","2","3"))


def layout(family):
    variant = "Survey Footnote" if family=="health_citations" else "Tag Version"
    missing = [clean_key(k) for k in (*pins.FIELDS,variant)]
    order = sorted(range(len(missing)), key=missing.__getitem__)
    options = [(item,tuple(item[i].encode() for i in order)) for item in domain(family)]
    return missing,options


def literal(family, provider, base, fingerprint, spec):
    missing, options = spec
    extra = context.context(provider,set(),family,1)
    extra.update(dict.fromkeys(pins.FIELDS,""))
    values = source.literal_fields(family,provider,base,extra)
    doc = {clean_key(k):v.strip() for k,v in zip(source.COLUMNS[family],values,strict=True)}
    require(len(doc)==24 and set(missing)<=doc.keys(), "original fields")
    # Reuse the exact normalized serialization of facilitysignal.normalize_finding.
    # Only the seven closed-domain CMS columns vary. Free text is always literal.
    marker = "__OCTOBER_INDICATOR__"
    doc.update(dict.fromkeys(missing,marker))
    template = json.dumps(doc,sort_keys=True,ensure_ascii=False).encode()
    require(template.count(marker.encode())==7, "reserved marker in source")
    template = template.replace(b"%",b"%%").replace(marker.encode(),b"%s")
    for values,encoded in options:
        if sha256(template % encoded).hexdigest()==fingerprint:
            return values
    raise ValueError("no exact original row")


def rows(db,family):
    dataset=builder.projection.history.CITATIONS[family]
    _,digest,total=pins.MEMBERS[family]
    meta=db.execute("""SELECT r.published_on,r.sha256,r.input_rows,r.stored_rows,r.duplicate_rows
        FROM releases r JOIN current_release c ON c.release_id=r.id WHERE r.dataset=? AND c.dataset=?""",
        (dataset,dataset)).fetchall()
    require([tuple(r) for r in meta]==[("2026-10-28",digest,total,total,0)], "original edition required")
    # The importer inserts each CSV in order. Treat any change in rowid order as
    # unverified until both the bridge and complete original CSV hashes agree.
    return db.execute("""SELECT ccn,state,row_hash,row_number() OVER (ORDER BY rowid) AS ordinal
        FROM findings WHERE dataset=? AND release_id=(SELECT release_id FROM current_release WHERE dataset=?)
        ORDER BY ccn,survey_date DESC,row_hash""",(dataset,dataset))


def derive(db,folder):
    root=Path(folder)
    require(not root.resolve().is_relative_to(pins.ROOT) and root.is_dir() and not root.is_symlink()
            and not any(root.iterdir()), "new private output directory")
    directory=pins.ROOT/"web/public-directory/nursing.json"
    require(sha(directory)==context.DIRECTORY_PIN and sha(pins.BASE/"manifest.json")==pins.BASE_PIN,
            "prior certified inputs")
    providers={r["ccn"]:r for r in json.loads(directory.read_bytes())["records"]}
    pack=json.loads((pins.BASE/"manifest.json").read_bytes())
    require(len(providers)==14686 and pack["release"]=="2026-10-28" and len(pack["shards"])==415,"release")
    prior=json.loads((pins.ROOT/"research/nursing_archive_member_readback_20261208.json").read_bytes())
    summaries=prior["priority_indicator_candidate"]["build"]["families"]
    payloads=defaultdict(dict)
    sparse=[]
    for family in pins.MEMBERS:
        index=defaultdict(list)
        for ccn,state,h,ordinal in rows(db,family):
            require(providers[ccn]["state"]==state,"provider state")
            index[ccn].append((h,ordinal))
        bridge=sha256()
        count=0
        spec=layout(family)
        for bucket,pin in sorted(pack["shards"].items()):
            records=reader.pinned_json(pins.BASE/"shards"/(bucket+".json"),pin)["records"]
            for ccn,rec in sorted(records.items()):
                data=payloads[bucket].setdefault(ccn,{})
                data[family]=[]
                provider=providers[ccn]
                for slot,(base,(fingerprint,ordinal)) in enumerate(zip(rec[family],index.pop(ccn,[]),strict=True)):
                    vals=literal(family,provider,base,fingerprint,spec)
                    data[family].append([ordinal,*vals[:-1]])
                    if vals[-1]=="29":
                        sparse.append(ordinal)
                    bridge.update(json.dumps([ccn,provider["state"],slot,ordinal,fingerprint],separators=(",",":")).encode()+b"\n")
                    count+=1
        require(not index and count==pins.MEMBERS[family][2] and
                bridge.hexdigest()==summaries[family]["bridge_digest"],"source-to-pack position drift")
    require(len(sparse)==len(set(sparse))==194,"footnote population")
    proof = builder.save_offline_candidate(root/"companion",pack,payloads,summaries)
    require(proof["manifest_sha256"]==pins.CANDIDATE_PIN,"private October manifest")
    body=dict(schema_version=1,scope=context.SERVING_LIMIT,directory_sha256=context.DIRECTORY_PIN,
              priority_companion_sha256=pins.CANDIDATE_PIN,release="2026-10-28",archive_sha256=pins.ARCHIVE_PIN,
              processing_date_literal="2026-10-01",fire_tag_version_literal="New",health_survey_footnote_literal="29",
              health_survey_footnote_ordinals=sorted(sparse),location_format="address,city,state,zip without inserted spaces")
    raw=(json.dumps(body,sort_keys=True,separators=(",",":"))+"\n").encode()
    context.verify_context_sidecar(raw)
    with (root/"context.json").open("xb") as out:
        out.write(raw)
    return proof


def check(root):
    receipt=source.check(root/"companion",root/"context.json")
    require(receipt["public_serving_allowed"] is False and
            all(receipt["families"][k]["sha256"]==v[1] and receipt["families"][k]["rows"]==v[2]
                for k,v in pins.MEMBERS.items()),"complete source reconstruction")
    return {k:{field:v[field] for field in ("rows","fields","cells","bytes","sha256")}
            for k,v in receipt["families"].items()}


def restore(path,root):
    with closing(readonly(path)) as db:
        proof=derive(db,root)
    return dict(candidate=proof,source_members=check(root))
