"""Fail closed when the independent frontend references stale assets."""
import argparse,hashlib,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/"product"
p=argparse.ArgumentParser();p.add_argument("--write",action="store_true");a=p.parse_args()
html=(ROOT/"index.html").read_text()
wanted=html
for asset in ("product.css","client.css","product.js"):
    digest=hashlib.sha256((ROOT/asset).read_bytes()).hexdigest()[:16]
    wanted,count=re.subn(r'"'+re.escape(asset)+r'(?:\?v=[0-9a-f]{16})?"','"'+asset+'?v='+digest+'"',wanted)
    if count!=1:raise SystemExit("Expected one independent frontend asset reference")
if a.write:(ROOT/"index.html").write_text(wanted)
elif wanted!=html:raise SystemExit("Independent frontend asset stamp mismatch")
print("GREENFIELD_ASSET_STAMP_PASS")
