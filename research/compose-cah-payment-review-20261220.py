"""Read-only FacilitySignal candidate composition; emits scratch sources, never runs GitHub workflows."""
import argparse, hashlib, json, re, subprocess
from pathlib import Path
PINS={
  "main": {
    "commit": "eeffe3b846d93abdf499d26bb8611025989f4524",
    "blobs": {
      "product.js": "e1cff852978214ac513754ac836ff49e6aa66492",
      "index.html": "971fee4f0977b29aca93a9dac5c4cef5ae659e27",
      "client.css": "ff33e9ef7ff978d8e445a7191137f0c66f81f95d",
      "product.css": "8d928d6f977fd942e991ef088c6884f85d0d84f0",
      "test_greenfield_product.py": "d394eaf950772a7b44d1e82caf8cb549986de964"
    }
  },
  "release": {
    "commit": "2cc9c9002f5f09d7ad3e4e1e8e9b836074a6e60e",
    "blobs": {
      "product.js": "59095aa580b22ecdb82c3e7b0f5967fa0404ed5a",
      "index.html": "c9bcb6cd5a6e7c81dd051909cd01349cb5526b5b",
      "client.css": "ff33e9ef7ff978d8e445a7191137f0c66f81f95d",
      "product.css": "8d928d6f977fd942e991ef088c6884f85d0d84f0",
      "test_greenfield_product.py": "850aff0866ef5a0f9e697c930c73c64ac275e024"
    }
  },
  "combined": {
    "commit": "23bb1eafd6358883a71ca8a4acd1426b0e0f8c9f",
    "blobs": {
      "product.js": "0996eba1bb125a0fe7e18a15d228a640a866e5e9",
      "index.html": "1a30cc2b81b2b24676edf42b776c0b7c5bafa9eb",
      "client.css": "a17d542e929841a91b034003386a7d67f3793b6e",
      "product.css": "8d928d6f977fd942e991ef088c6884f85d0d84f0",
      "test_greenfield_product.py": "d8aad1ba293b4f13ad478765ff2c7a582ee3ec65"
    }
  },
  "cah": {
    "commit": "2be54f2cd5a0bf1d4dca01c8363787b8f11855c5",
    "blobs": {
      "product.js": "7cb80236401a63da9f6cd5438e9b5b858ac4a356",
      "index.html": "524ce74d64315bb32b0b8ed7b273fa5b1ff1bf65",
      "client.css": "ff33e9ef7ff978d8e445a7191137f0c66f81f95d",
      "product.css": "8d928d6f977fd942e991ef088c6884f85d0d84f0",
      "test_greenfield_product.py": "d394eaf950772a7b44d1e82caf8cb549986de964"
    }
  },
  "payment": {
    "commit": "9ca6d34de63b661d9340831fa9df6efd60f9bd69",
    "blobs": {
      "product.js": "b0e35570986446cd6206ad92d7eb4dc6d6716115",
      "index.html": "c460c142467c7a5f445341626b234f73e880e985",
      "client.css": "ff33e9ef7ff978d8e445a7191137f0c66f81f95d",
      "product.css": "8d928d6f977fd942e991ef088c6884f85d0d84f0",
      "test_greenfield_product.py": "03b166a6b4580dd86dfa1959160d5221d63da9b7"
    }
  },
  "emtala": {
    "commit": "430ab4acf235a0aa81be50ef648482eea5a6d872",
    "blobs": {
      "product.js": "3ab613903a98c79ab57181a7c66f264c98a3c5b4",
      "index.html": "73611ea1886feeff818881513d630c03665ec0a0",
      "client.css": "ff33e9ef7ff978d8e445a7191137f0c66f81f95d",
      "product.css": "8d928d6f977fd942e991ef088c6884f85d0d84f0",
      "test_greenfield_product.py": "1bdf586fa602986daef7f452d95894f0088c360d"
    }
  }
}

def blob(b):
    return hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()

def main():
    a=argparse.ArgumentParser()
    a.add_argument("input",type=Path,help="Folders main, release, combined, emtala, cah and payment with the pinned basenames")
    a.add_argument("out",type=Path)
    p=a.parse_args()
    assert not p.out.exists(),"Require a fresh output path"
    p.out.mkdir(parents=True)
    for label,pin in PINS.items():
        for n,sha in pin["blobs"].items():
            assert blob((p.input/label/n).read_bytes())==sha,(label,n,"input Git blob mismatch")
    def merge(left, base, ours):
        r=subprocess.run(["git","merge-file","-p",str(left),str(base),str(ours)],capture_output=True,check=False)
        assert not r.returncode,(left,ours,"merge conflict",r.returncode)
        return r.stdout
    for label in ("main","release","combined","emtala"):
        root=p.out/label
        product=root/"product"
        product.mkdir(parents=True)
        N=p.input/label
        m=p.input/"main"
        ca=p.input/"cah"
        pa=p.input/"payment"
        js="product.js"
        ca_first=root/"cah-first.js"
        pay_first=root/"payment-first.js"
        ca_first.write_bytes(merge(N/js,m/js,ca/js))
        pay_first.write_bytes(merge(N/js,m/js,pa/js))
        product_js=merge(ca_first,m/js,pa/js)
        assert product_js==merge(pay_first,m/js,ca/js),(label,"merge order changed bytes")
        def take(d,x,y):
            assert d.count(x)==d.count(y)==1
            return d[d.index(x):d.index(y)]
        assert take(product_js,b"const cahPin=",b"async function appendCah(")==take((ca/js).read_bytes(),b"const cahPin=",b"async function appendCah(")
        assert take(product_js,b"const paymentPin=",b"/* Current PCHQR")==take((pa/js).read_bytes(),b"const paymentPin=",b"/* Current PCHQR")
        (product/js).write_bytes(product_js)
        subprocess.run(["node","--check",str(product/js)],check=True)
        html=(N/"index.html").read_bytes()
        entry={}
        for name in ("client.css","product.css",js):
            if name!=js:
                (product/name).write_bytes((N/name).read_bytes())
            chunk=(product/name).read_bytes()
            full=hashlib.sha256(chunk).hexdigest()
            entry[name]=full
            html, count=re.subn(rb'"'+re.escape(name.encode())+rb'(?:\?v=[0-9a-f]{16})?"',b'"'+name.encode()+b'?v='+full[:16].encode()+b'"',html)
            assert count==1,(label,name,"bad cache reference")
        (product/"index.html").write_bytes(html)
        entry["index.html"]=hashlib.sha256(html).hexdigest()
        test=merge(N/"test_greenfield_product.py",m/"test_greenfield_product.py",pa/"test_greenfield_product.py")
        (root/"test_greenfield_product.py").write_bytes(test)
        subprocess.run(["python","-m","py_compile",str(root/"test_greenfield_product.py")],check=True)
        entry["test_greenfield_product.py"]=hashlib.sha256(test).hexdigest()
        print(json.dumps({"anchor":label,"commit":PINS[label]["commit"],"assets":entry},sort_keys=True),flush=True)

if __name__=="__main__":
    main()
