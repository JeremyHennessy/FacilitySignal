"""Institutional October citation extension for the two edition-pinned CMS families."""
from collections import Counter
from hashlib import sha256
import json

from build_combined import require
from scripts import nursing_original_field_projection as fields
from scripts import reconstruct_nursing_citation_members as source

FAMILIES=("health_citations","fire_citations")
HEADER=dict(version=1,edition="2026-10-28",base=fields.BASE_PIN,directory=fields.DIRECTORY_PIN,
            families=list(FAMILIES),sources=[fields.MEMBERS[k][1] for k in FAMILIES],
            processing="2026-10-01",fire_tag_version="New",health_footnote="29")


def compact(values,footnote):
    # High digits identify the original one-based source row. The low byte
    # contains the cycle, five independent CMS Y/N indicators and footnote 29.
    ordinal,cycle,*flags=values
    require(type(ordinal) is int and 1<=ordinal<=418682 and cycle in ("1","2","3")
            and len(flags)==5 and all(f in ("Y","N") for f in flags),"citation values")
    return ordinal*256+int(cycle)+sum((v=="Y")<<(i+2) for i,v in enumerate(flags))+128*int(footnote)


def expand(code,family):
    require(family in FAMILIES and type(code) is int,"original citation code")
    ordinal,low=divmod(code,256)
    require(1<=ordinal<=fields.MEMBERS[family][2] and 1<=low%4<=3
            and (family==FAMILIES[0] or low<128),"citation domain")
    return [ordinal,str(low%4),*("Y" if low&(4<<i) else "N" for i in range(5))],bool(low&128)


def body(records):
    return (json.dumps(dict(HEADER,records=records),sort_keys=True,separators=(",",":"))+"\n").encode()


def project(root):
    view=fields.OriginalFieldProjection(root/"companion",root/"context.json")
    records={}
    for bucket,pin in view.manifest["shards"].items():
        src=fields.pinned_json(view.candidate/"shards"/(bucket+".json"),pin)
        base=fields.pinned_json(fields.BASE/"shards"/(bucket+".json"),view.base["shards"][bucket])
        require(src["bucket"]==base["bucket"]==bucket and src["records"].keys()==base["records"].keys(),
                "provider keys")
        for ccn,pair in src["records"].items():
            require(ccn in view.providers and ccn not in records and set(pair)==set(FAMILIES),"provider")
            result=[]
            for family in FAMILIES:
                require(len(pair[family])==len(base["records"][ccn][family]),"position coverage")
                rows=[]
                for literal in pair[family]:
                    note=family==FAMILIES[0] and literal[0] in view.positions
                    code=compact(literal,note)
                    require(expand(code,family)==(literal,note),"indicator round trip")
                    rows.append(code)
                result.append(rows)
            records[ccn]=result
    require(records.keys()==view.providers.keys(),"provider coverage")
    return body(records)


def reconcile(raw):
    # Reconstruct all 48 column positions using only the proposed extension,
    # the existing certified directory and the public citation pack.
    doc=json.loads(raw)
    records=doc.pop("records")
    require(doc==HEADER and len(records)==14686 and body(records)==raw,"extension format")
    directory=(fields.ROOT/"web/public-directory/nursing.json").read_bytes()
    pack=(fields.BASE/"manifest.json").read_bytes()
    require(sha256(directory).hexdigest()==HEADER["directory"] and sha256(pack).hexdigest()==HEADER["base"],
            "public anchor")
    providers={r["ccn"]:r for r in json.loads(directory)["records"]}
    require(records.keys()==providers.keys(),"provider coverage")
    output={}
    for k,family in enumerate(FAMILIES):
        _,expected,total=fields.MEMBERS[family]
        entries=[None]*(total+1)
        entries[0]=source.line(source.COLUMNS[family],header=True)
        stats=Counter()
        for bucket,pin in json.loads(pack)["shards"].items():
            base=fields.pinned_json(fields.BASE/"shards"/(bucket+".json"),pin)
            for ccn,row in base["records"].items():
                require(len(records[ccn])==2,"pair")
                for value,finding in zip(records[ccn][k],row[family],strict=True):
                    values,note=expand(value,family)
                    ordinal=values[0]
                    require(entries[ordinal] is None,"duplicate position")
                    context=fields.omitted_fields(providers[ccn],{ordinal} if note else set(),family,values)
                    cols=source.literal_fields(family,providers[ccn],finding,context)
                    entries[ordinal]=source.line(cols)
                    stats["cycle_"+values[1]]+=1
                    stats["footnote_29"]+=int(note)
                    stats["both_standard_and_complaint"]+=int(values[2:4]==["Y","Y"])
                    for i,label in enumerate(("standard","complaint","infection","idr","iidr")):
                        stats[label]+=int(values[i+2]=="Y")
        digest=sha256()
        size=0
        for entry in entries:
            require(entry is not None,"missing source row")
            digest.update(entry)
            size+=len(entry)
        require(digest.hexdigest()==expected and size==source.SIZES[family],"public source mismatch")
        output[family]=dict(stats,rows=total,bytes=size,sha256=expected,fields=24)
    return output
