"""Qualify the canonical directory candidate against the exact retained 25-pack public runtime.
No Azure credentials, publisher request, public deployment or prior artifact mutation.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT=Path(__file__).resolve().parents[1]
MARKER="1693a7b36999e74749741e028fa1f6f7c07ce1b00a8fe1269b410985f7ca84ae"
DEPLOYED="197a0e86cb0266516b13f21be273a44f3621375f"
BASE_ASSETS={"product/product.css":"4eb383e632f01c5db16987379b1d65b72569d827ce6a7a45d0961239a5bbdbbf",
             "product/index.html":"ec125193c4850b5cef66300c373a2ebbbdd3fa220517ceec79981079a793c0cb",
             "product/product.js":"aa1ecb46d9a1edafd3269ebce9e88568dd75ff2b870addd5ead485affa878a60",
             "product/client.css":"2d3ebb13e18628ef8964f132b8d0d1e5d833170729024ee64b7c0de37714bbcf"}
CANDIDATE_ASSETS={"product/product.css":"aa856c3a096cb356dbc2640ad2cf4362f5f8d8d8d1f25f31a8c30a8802eee512",
                  "product/index.html":"f8f307803d6ecb3fe919ef4418d56ccb62a9fbea21d5a2e6355b12a92692308f",
                  "product/product.js":"e157e2222b7709a1604b15ab047ab1e79780c78b0cb599af4afa80be85b8aeb0",
                  "product/client.css":"c32c4a2179d1bbe520a538b792d6a48321fe43da4c1bffae97be94b52018b582"}
TEST_BLOB="2f77c4c43ae90861696a8a5de15f12c3845d7f5b"
# A separate exact candidate profile keeps historical acceptance reproducible.
PORTFOLIO_ENFORCEMENT_ASSETS={
    **CANDIDATE_ASSETS,
    "product/index.html":"9fc7cab5e3e0d130e31116d77e1381cfc0b154cf9c3a4687ecb802e6468ce99b",
    "product/product.js":"5b1ace7722dd89091a8b74dc4c9dd5009b425064ed52aa7e2fae0c61662988d7",
}
PORTFOLIO_ENFORCEMENT_TEST_BLOB="c185d9ed84aa9995eaa22613940d77e447c4a6f0"
# Exact ASC bounded-readiness candidate, independent of prior accepted profiles.
ASC_BOUNDED_ASSETS={**PORTFOLIO_ENFORCEMENT_ASSETS,
    "product/index.html":"1793af9e6a46a472faed3a50aa0a6560a8af53e80934a04c5e4d0ac371a052df",
    "product/product.js":"2376586f6ca9d37abd9116ed6dd37fd2ab72c1908e495ee6fa3fce637ca6a34d",
}
ASC_BOUNDED_TEST_BLOB="07cfed7da5b8d4f3e8c6f9fe28bcee005020ede3"
# Exact HHA retry candidate; all existing source and asset pins remain binding.
HHA_RETRY_ASSETS={**ASC_BOUNDED_ASSETS,
    "product/index.html":"e75e8b29eab15a41506e242b58a14eab41e45c8ac52a813c3fe5b7a360df45bc",
    "product/product.js":"75a342c4f5737d8c4b104360035e94b984d210f4f70debe2811918be010a1042",
}
HHA_RETRY_TEST_BLOB="3bba698db2fb23379a8249baafac93aa20ba17f1"

# Exact nursing date-context defaults, preserving the tested HHA and ASC candidate gates.
NURSING_DATE_DEFAULT_ASSETS={**HHA_RETRY_ASSETS,
    "product/index.html":"1228aebbc1ff18bf2fd1e3efc7d75d53c1b49f96b7985c9a15dbd54df225731a",
    "product/product.js":"1fc5cef98a289009f7d9d30a067fe0185f8ff746d5379cf87e775c0f57f95ccf",
}
NURSING_DATE_DEFAULT_TEST_BLOB="38a979220d1331cbb557d99fd6f5c01613baa113"

# Exact source-link candidate against the already deployed #621 public runtime.
NURSING_DATE_LINKS_ASSETS={
    "product/index.html":"a2b996588ee6181a3ac4e91de898eab4cd15c4bb70f162b59053ae303dc90af2",
    "product/product.js":"889ff427aa56019532a0eacce32f7bbedc5a35af9931750701b75d78ba02a47e",
}
NURSING_DATE_LINKS_TEST_BLOB="34a4de24c7df543dd2a9a951778b09dc2d52a003"
NURSING_DATE_LINKS_BASE="14b84e401602dbe388558c3f6718732722de631b"
NURSING_DATE_LINKS_BASE_MARKER="f94272125096db69f4f17f344740c397c431c525f7d5df7e404e6d93ed7f4e11"

# Exact pinned source for the bounded same-tag investigation candidate.
NURSING_SAME_TAG_ASSETS={
    "product/index.html":"a66105821552cc1590e16602e8ce5ded465385cbed6b5f5b7a13a8204c77a3e5",
    "product/product.css":"3a446013619540858ba2100d3941f7e2508c2888ccf0abe3cbc584fe369b0d12",
    "product/product.js":"27abf8883aa60645b13345c03ee673dda2579e6145e269310ea5980c78141bdd",
}
NURSING_SAME_TAG_TEST_BLOB="30e8d4f959598590fbeba9c0dc46b08bb4a72ec1"
NURSING_SAME_TAG_BASE="da8068172f9f06d656225e0b8788a876af323e71"
NURSING_SAME_TAG_MARKER="49ab1a9626ee574cecda9b9a09636415d0eb9283b4fff3aa7f7055f7fe4216b8"

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def require(ok, message):
    if not ok:
        raise ValueError(message)

def unpack(archive, root, nursing_date_links=False, nursing_same_tag=False):
    # Independently measured exact retained artifact; candidate selects only one named baseline.
    size=715673600 if nursing_date_links or nursing_same_tag else 715622400
    payload=712749962 if nursing_same_tag else 712748260 if nursing_date_links else 712699976
    tar_pin="88d31648e3f9ea0a0a307ca2356bec844fcc115054fbc3e8387575d5496eb74b" if nursing_same_tag else "4aa58c560f86655b122a384a48a39097d9b82a6b336672ed9c127d6a4bcd793d" if nursing_date_links else "a58383b66ca927ef4f87e62680c6c681330782444562862f16a80d34fd0a898a"
    marker_pin=NURSING_SAME_TAG_MARKER if nursing_same_tag else NURSING_DATE_LINKS_BASE_MARKER if nursing_date_links else MARKER
    deployed=NURSING_SAME_TAG_BASE if nursing_same_tag else NURSING_DATE_LINKS_BASE if nursing_date_links else DEPLOYED
    run="48199685162" if nursing_same_tag else "48191693349" if nursing_date_links else "47377165884"
    require(archive.stat().st_size == size, "exact sealed tar size")
    h = hashlib.sha256()
    with archive.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    require(h.hexdigest() == tar_pin,
            "exact sealed tar checksum")
    with tarfile.open(archive) as t:
        members = t.getmembers()
        require(len(members) == 3818 and sum(m.isfile() for m in members) == 3762
                and sum(m.isdir() for m in members) == 56
                and sum(m.size for m in members) == payload,
                "exact sealed archive inventory")
        require(all((m.isfile() or m.isdir()) and not m.name.startswith("/") and
                    ".." not in Path(m.name).parts for m in members), "sealed archive paths")
        t.extractall(root, filter="data")
    marker = (root/"regulatory-delivery.json").read_bytes()
    require(digest(marker) == marker_pin, "exact deployed marker")
    d = json.loads(marker)
    require(d["source_commit"] == deployed and d["workflow_run"] == run
            and d["source_observations"] == 4526547, "exact deployed scope")
    require(sum(p.is_file() for p in root.rglob("*")) == 3762, "sealed file population")



def inventory(root):
    return {str(p.relative_to(root)):{"bytes":p.stat().st_size,"sha256":digest(p.read_bytes())}
            for p in sorted(root.rglob("*")) if p.is_file()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sealed",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--observe-entry",action="store_true",help="Diagnostic only; do not execute or claim full gate")
    p.add_argument("--portfolio-enforcement",action="store_true",help="Use the exact independent portfolio-enforcement candidate pins")
    p.add_argument("--asc-bounded",action="store_true",help="Use the exact ASC bounded-readiness candidate pins")
    p.add_argument("--hha-pinned-retry",action="store_true",help="Use the exact HHA pinned retry candidate pins")
    p.add_argument("--nursing-date-default",action="store_true",help="Use exact nursing date-context candidate pins")
    p.add_argument("--nursing-date-links",action="store_true",help="Qualify exact nursing date links over deployed #621")
    p.add_argument("--nursing-same-tag",action="store_true",help="Use exact #623 production bundle for same-tag history")
    args=p.parse_args()
    require(sum((args.nursing_same_tag,args.nursing_date_links,args.nursing_date_default,args.hha_pinned_retry,args.asc_bounded,args.portfolio_enforcement))<=1, "one exact candidate profile")
    assets=NURSING_SAME_TAG_ASSETS if args.nursing_same_tag else NURSING_DATE_LINKS_ASSETS if args.nursing_date_links else NURSING_DATE_DEFAULT_ASSETS if args.nursing_date_default else HHA_RETRY_ASSETS if args.hha_pinned_retry else ASC_BOUNDED_ASSETS if args.asc_bounded else PORTFOLIO_ENFORCEMENT_ASSETS if args.portfolio_enforcement else CANDIDATE_ASSETS
    test_blob=NURSING_SAME_TAG_TEST_BLOB if args.nursing_same_tag else NURSING_DATE_LINKS_TEST_BLOB if args.nursing_date_links else NURSING_DATE_DEFAULT_TEST_BLOB if args.nursing_date_default else HHA_RETRY_TEST_BLOB if args.hha_pinned_retry else ASC_BOUNDED_TEST_BLOB if args.asc_bounded else PORTFOLIO_ENFORCEMENT_TEST_BLOB if args.portfolio_enforcement else TEST_BLOB
    with tempfile.TemporaryDirectory(prefix="portfolio-restored-runtime-") as td:
        root=Path(td)
        unpack(args.sealed,root,args.nursing_date_links,args.nursing_same_tag)
        before=inventory(root)
        require(len(before)==3762,"exact sealed inventory")
        require(all(before[k]["sha256"]==v for k,v in ({**NURSING_DATE_DEFAULT_ASSETS,**NURSING_DATE_LINKS_ASSETS} if args.nursing_same_tag else NURSING_DATE_DEFAULT_ASSETS if args.nursing_date_links else BASE_ASSETS).items()),"exact deployed base assets")
        for name,pin in assets.items():
            raw=(ROOT/name).read_bytes()
            require(digest(raw)==pin,"exact qualified candidate asset")
            (root/name).write_bytes(raw)
        after=inventory(root)
        require(set(before)==set(after) and {k for k in before if before[k]!=after[k]}==set(assets),
                "only exact cumulative intended runtime changes")
        require(all((root/"web"/pack/"manifest.json").is_file()
                    for pack in ("cms-qcor-hospice","cms-qcor-hha-factual")),"full restored public packs")
        test=(ROOT/"scripts/test_greenfield_product.py").read_bytes()
        require(hashlib.sha1(("blob "+str(len(test))+"\0").encode()+test).hexdigest()==test_blob,
                "exact directory candidate test including retained 304 verification")
        scripts=root/"scripts"
        scripts.mkdir()
        (scripts/"test_greenfield_product.py").write_bytes(test)
        receipt={"status":"PREPARED","deployed_base_commit":NURSING_SAME_TAG_BASE if args.nursing_same_tag else NURSING_DATE_LINKS_BASE if args.nursing_date_links else DEPLOYED,
                 "base_marker_sha256":NURSING_SAME_TAG_MARKER if args.nursing_same_tag else NURSING_DATE_LINKS_BASE_MARKER if args.nursing_date_links else MARKER,
                 "runtime_files":len(before),"unchanged_runtime_files":len(before)-len(assets),
                 "changed_runtime_paths":sorted(assets),"candidate_asset_sha256":assets,
                 "test_git_blob":test_blob,"test_sha256":digest(test),"public_runtime_packs":25,
                 "hha_hospice_present":True,"public_promotion":False}
        args.receipt.write_text(json.dumps(receipt,indent=2)+"\n")
        if args.observe_entry:
            diagnostic=args.receipt.with_name("portfolio-entry-observation.json")
            receipt.update(status="ENTRY_DIAGNOSTIC_ONLY",full_gate_executed=False)
            try:
                subprocess.run([sys.executable,str(ROOT/"scripts/observe_portfolio_entry.py"),
                                "--runtime",str(root),"--output",str(diagnostic)],cwd=root,check=True)
                raw=diagnostic.read_bytes()
                require(json.loads(raw)["status"]=="ENTRY_OBSERVED_FULL_GATE_NOT_RUN","entry observation status")
                receipt.update(status="ENTRY_OBSERVED_FULL_GATE_NOT_RUN",entry_observation_sha256=digest(raw))
            except Exception:
                receipt["status"]="ENTRY_DIAGNOSTIC_FAILED"
                raise
            finally:
                args.receipt.write_text(json.dumps(receipt,indent=2)+"\n")
            return
        try:
            if args.hha_pinned_retry or args.nursing_date_default or args.nursing_date_links or args.nursing_same_tag:
                subprocess.run(["node",str(ROOT/"tests/verify_hha_pinned_retry.mjs")],check=True)
                receipt["hha_pinned_retry_unit_gate"]="PASS"
            if args.asc_bounded or args.hha_pinned_retry or args.nursing_date_default or args.nursing_date_links or args.nursing_same_tag:
                audit=subprocess.run(["node",str(ROOT/"tests/verify_asc_bounded_catalog.mjs"),str(ROOT),str(root/"web")],check=True,capture_output=True,text=True)
                receipt["asc_bounded_population_check"]=json.loads(audit.stdout)
                require(receipt["asc_bounded_population_check"]["population"]==5786 and receipt["asc_bounded_population_check"]["maxConcurrent"]==8,"exact bounded ASC readback")
            if args.nursing_same_tag:
                audit=subprocess.run(["node",str(ROOT/"research/check_nursing_same_tag_history_20261209.mjs"),
                                      str(root/"product/product.js"),str(root/"web/cms-nursing-regulatory")],check=True,capture_output=True,text=True)
                receipt["exact_same_tag_population_check"]=json.loads(audit.stdout)
                require(receipt["exact_same_tag_population_check"]["exactRows"]==619069,"exact same-tag oracle")
            subprocess.run([sys.executable,str(scripts/"test_greenfield_product.py")],cwd=root,check=True)
            report=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"greenfield-product-evidence/report.json"
            raw=report.read_bytes();result=json.loads(raw)
            require(result["status"]=="PASS" and result["mode"]=="candidate" and
                    result["widths"]==[390,768,1024,1440,1920,2560,3440],"full local candidate browser gate")
            receipt.update(status="PASS",report_sha256=digest(raw),layout_checks=len(result["layout_checks"]))
        except Exception:
            receipt["status"]="FAIL"
            raise
        finally:
            args.receipt.write_text(json.dumps(receipt,indent=2)+"\n")
if __name__=="__main__":
    main()
