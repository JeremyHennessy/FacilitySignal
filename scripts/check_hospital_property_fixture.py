"""PR-only browser exercise. Synthetic amounts in a temporary copy, no artifacts."""
from hashlib import sha256
import json
import os
from pathlib import Path
from random import Random
import shutil
from tempfile import TemporaryDirectory
from unittest.mock import patch

from build_combined import require
from scripts import check_hospital_property as test
from scripts import hospital_property_admission as hp


def fixture():
    records,_=hp.source.scope()
    totals=hp.policy()["proofs"][1]["counts"]["states"]
    rng=Random(49)
    columns=[]
    for name in hp.hp.PROPERTY:
        counts=totals[name]
        values=[None]*counts.get("absent",0)+["0"]*counts.get("zero",0)
        values+=["-7"]*counts.get("negative",0)
        values+=[str(2+i%10) for i in range(counts.get("positive",0))]
        rng.shuffle(values)
        columns.append(values)
    rows=[[[r[k] for k in hp.hp.KEYS],list(v),["both_absent" if a is None else "equal_one" for a in v[-9:]]]
          for r,v in zip(records,zip(*columns,strict=True),strict=True)]
    return hp.hp.encode(dict(hp.hp.property_header(),records=rows))


def main():
    require(os.environ.get("GITHUB_EVENT_NAME")=="pull_request" and not os.environ.get("AZURE_STORAGE_KEY"),
            "offline PR only")
    raw=fixture()
    digest=sha256(raw).hexdigest()
    require(digest!=hp.FILE["sha256"],"reject any real file")
    with TemporaryDirectory() as temp:
        path=Path(temp)
        tree=path/"offline"
        target=tree/hp.PATH
        target.parent.mkdir(parents=True)
        target.write_bytes(raw)
        for item in (hp.ROOT/"web").iterdir():
            (tree/"web"/item.name).symlink_to(item,target_is_directory=item.is_dir())
        shutil.copytree(hp.ROOT/"product",tree/"product")
        js=tree/"product/product.js"
        src=js.read_text()
        require(src.count(hp.FILE["sha256"])==1,"one offline pin")
        src=src.replace(hp.FILE["sha256"],digest)
        src=src.replace('"bytes":'+str(hp.FILE["bytes"])+',"checks":','"bytes":'+str(len(raw))+',"checks":')
        js.write_text(src)
        with test.runtime.site(tree) as base,patch.dict(hp.FILE,sha256=digest,bytes=len(raw)), \
             patch.object(hp,"validate",lambda b:json.loads(b)["records"]):
            keyed,pair=test.fixtures(raw)
            with test.sync_playwright() as engine,engine.chromium.launch(headless=True) as browser:
                for width in (390,1440):
                    test.check(browser,base,width,path,keyed,pair,"")
    print("Temporary synthetic hospital display and CSV checks passed. No financial evidence emitted.")


if __name__=="__main__":
    main()
