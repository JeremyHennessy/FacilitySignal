
from pathlib import Path
import json,hashlib,csv,threading
from urllib.parse import urlencode,parse_qs,urlsplit
import os,base64,io
from PIL import Image
root='https://jeremyhennessy.github.io/FacilitySignal/product/'
out=Path(os.environ['RUNNER_TEMP'])/'check'
out.mkdir(exist_ok=True)

files=sorted(out.glob('*-False.png'))
assert len(files)==7
board=Image.new("RGB",(960,720),"white")
for i,f in enumerate(files):
 other=f.with_name(f.name.replace("False","True"))
 print("TARGET",f.name,f.read_bytes()==other.read_bytes())
 im=Image.open(f).convert("RGB")
 im.thumbnail((318,238))
 board.paste(im,((i%3)*320,(i//3)*240))
buf=io.BytesIO()
board.save(buf,format="JPEG",quality=80)
data=base64.b64encode(buf.getvalue()).decode()
for i in range(0,len(data),1900): print("SCREEN",data[i:i+1900])
print("CHECKED",len(data))
