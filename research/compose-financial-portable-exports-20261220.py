"""Exact-source financial CSV review assembly. Does not call GitHub or deploy."""
import argparse, hashlib, itertools, json, re, subprocess
from pathlib import Path
pins=json.loads("{\"main\":{\"ref\":\"eeffe3b846d93abdf499d26bb8611025989f4524\",\"blobs\":[\"e1cff852978214ac513754ac836ff49e6aa66492\",\"971fee4f0977b29aca93a9dac5c4cef5ae659e27\",\"ff33e9ef7ff978d8e445a7191137f0c66f81f95d\",\"8d928d6f977fd942e991ef088c6884f85d0d84f0\"]},\"combined\":{\"ref\":\"23bb1eafd6358883a71ca8a4acd1426b0e0f8c9f\",\"blobs\":[\"0996eba1bb125a0fe7e18a15d228a640a866e5e9\",\"1a30cc2b81b2b24676edf42b776c0b7c5bafa9eb\",\"a17d542e929841a91b034003386a7d67f3793b6e\",\"8d928d6f977fd942e991ef088c6884f85d0d84f0\"]},\"release\":{\"ref\":\"2cc9c9002f5f09d7ad3e4e1e8e9b836074a6e60e\",\"blobs\":[\"59095aa580b22ecdb82c3e7b0f5967fa0404ed5a\",\"c9bcb6cd5a6e7c81dd051909cd01349cb5526b5b\",\"ff33e9ef7ff978d8e445a7191137f0c66f81f95d\",\"8d928d6f977fd942e991ef088c6884f85d0d84f0\"]},\"emtala\":{\"ref\":\"430ab4acf235a0aa81be50ef648482eea5a6d872\",\"blobs\":[\"3ab613903a98c79ab57181a7c66f264c98a3c5b4\",\"73611ea1886feeff818881513d630c03665ec0a0\",\"ff33e9ef7ff978d8e445a7191137f0c66f81f95d\",\"8d928d6f977fd942e991ef088c6884f85d0d84f0\"]},\"cost\":{\"ref\":\"ef46ca26b071d292e7420f5dfba6a94fb8410b36\",\"blobs\":[\"4e2dd4ef6945e40db95be8d2e9b6678b0dd4eef6\",\"50153cea6d6ea8d859ccc0e8775993795544b338\",\"ff33e9ef7ff978d8e445a7191137f0c66f81f95d\",\"8d928d6f977fd942e991ef088c6884f85d0d84f0\"]},\"cah\":{\"ref\":\"2be54f2cd5a0bf1d4dca01c8363787b8f11855c5\",\"blobs\":[\"7cb80236401a63da9f6cd5438e9b5b858ac4a356\",\"524ce74d64315bb32b0b8ed7b273fa5b1ff1bf65\",\"ff33e9ef7ff978d8e445a7191137f0c66f81f95d\",\"8d928d6f977fd942e991ef088c6884f85d0d84f0\"]},\"fiscal\":{\"ref\":\"bb99e3137cc9018e531449507a812812e4d9e8a3\",\"blobs\":[\"5ffe5f402822be9747cd84cd6e8487a93fed20a7\",\"2ade449f168a8ac907f3d999ad92cd0efb934fc1\",\"ff33e9ef7ff978d8e445a7191137f0c66f81f95d\",\"8d928d6f977fd942e991ef088c6884f85d0d84f0\"]},\"payment\":{\"ref\":\"9ca6d34de63b661d9340831fa9df6efd60f9bd69\",\"blobs\":[\"b0e35570986446cd6206ad92d7eb4dc6d6716115\",\"c460c142467c7a5f445341626b234f73e880e985\",\"ff33e9ef7ff978d8e445a7191137f0c66f81f95d\",\"8d928d6f977fd942e991ef088c6884f85d0d84f0\"]}}")
paths=("product.js","index.html","client.css","product.css")
targets=("main","release","combined","emtala","fiscal")
parser=argparse.ArgumentParser()
parser.add_argument("input",type=Path,help="Directories from the pinned commits, with each basename as listed above")
parser.add_argument("output",type=Path)
args=parser.parse_args()
def digest(x): return hashlib.sha256(x).hexdigest()
def blob(x): return hashlib.sha1(f"blob {len(x)}".encode()+bytes([0])+x).hexdigest()
def patch_once(d,a,b):
    assert d.count(a)==1, a
    return d.replace(a,b,1)
def section(d,a,b):
    assert d.count(a)==d.count(b)==1
    return d[d.index(a):d.index(b)]
def assets(label,anchor,js):
    out=args.output/label
    out.mkdir()
    (out/"product.js").write_bytes(js)
    h=(args.input/anchor/"index.html").read_bytes()
    hashes={"product.js":digest(js)}
    for n in paths[2:]:
        value=(args.input/anchor/n).read_bytes()
        (out/n).write_bytes(value)
        hashes[n]=digest(value)
    for n,v in hashes.items():
        h,count=re.subn(rb'"'+re.escape(n.encode())+rb'(?:\?v=[0-9a-f]{16})?"',b'"'+n.encode()+b'?v='+v[:16].encode()+b'"',h)
        assert count==1,(label,n)
    (out/"index.html").write_bytes(h)
    subprocess.run(["node","--check",str(out/"product.js")],check=True)
    print(json.dumps(dict(label=label,product=hashes["product.js"],entry=digest(h),client_css=hashes["client.css"])))
def merge(x,base,y):
    a=args.output/"temp.js";a.write_bytes(x)
    p=subprocess.run(["git","merge-file","-p",str(a),str(base),str(y)],capture_output=True,check=False)
    assert p.returncode==0,(y,p.returncode)
    return p.stdout
for n,pin in pins.items():
    for file,claimed in zip(paths,pin["blobs"]):
        assert blob((args.input/n/file).read_bytes())==claimed,(n,file)
args.output.mkdir()
get=lambda n:(args.input/n/"product.js").read_bytes()
base=args.input/"main"/"product.js"
nursing=(b'function nursingCostCSV(',b'function nursingStatementMatches(')
hospital=(b'function hospitalFiscalMatrix(',b'function hospitalFinancialCSV(')
old=section(get("main"),*hospital)
fixed=patch_once(old,b"new URL(href,location.href)",b"new URL(href,location.origin+location.pathname)")
candidate=patch_once(get("cost"),old,fixed)
assets("finance-only","main",candidate)
cp=args.output/"finance-only"/"product.js"
for target in targets:
    variants=[]
    for order in itertools.permutations([cp,args.input/"cah"/"product.js",args.input/"payment"/"product.js"]):
        d=get(target)
        for other in order: d=merge(d,base,other)
        variants.append(d)
    assert all(d==variants[0] for d in variants),(target,"merge order")
    d=variants[0]
    assert section(d,*hospital)==fixed and section(d,*nursing)==section(candidate,*nursing)
    assert section(d,b"const cahPin=",b"async function appendCah(")==section(get("cah"),b"const cahPin=",b"async function appendCah(")
    assert section(d,b"const paymentPin=",b"/* Current PCHQR")==section(get("payment"),b"const paymentPin=",b"/* Current PCHQR")
    if target=="fiscal":
        delta=subprocess.run(["git","diff","--no-index","--unified=0",str(base),str(args.input/target/"product.js")],capture_output=True).stdout
        lines=[line[1:] for line in delta.splitlines() if line.startswith(b"+") and not line.startswith(b"+++")]
        assert lines and all(line in d for line in lines),"Hospital survey export overwritten"
    assets(target,target,d)
