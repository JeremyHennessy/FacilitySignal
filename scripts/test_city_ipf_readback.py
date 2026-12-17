import json,hashlib,os,io,base64
from pathlib import Path
from PIL import Image
root=Path(os.environ['RUNNER_TEMP'])
a=next((root/'prep').rglob('greenfield-product-evidence'))
b=next((root/'live').rglob('greenfield-product-live'))
def read(d):
 return json.loads((d/'report.json').read_bytes())
def index(d):
 return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in d.rglob('*.png')}
x,y=index(a.parent),index(b.parent)
print('COMPARE',len(x),len(y),sum(v==x.get(k) for k,v in y.items()))
expected=read(a)['entry_checks'][0]['browser_asset_sha256']
assert expected['product.js']=='cc9564492353981c83e614943b3286e3ea57a153a6f453bfe7a874b869919966'
widths=[390,768,1024,1440,1920,2560,3440]
assert read(b)['widths']==widths
visits=read(b)['entry_checks']
assert {r['url'] for r in visits}=={'https://jeremyhennessy.github.io/FacilitySignal/product/'+q for q in ('','?utm_source=chatgpt.com')}
assert all(r['warm_reload'] and r['browser_asset_sha256']==expected for r in visits)
for mode,d in [('prepared',a.parent),('live',b)]:
 w=json.loads(next(d.rglob('water-review.json')).read_bytes())
 assert w['status']=='PASS' and w['mode']==mode and w['widths']==widths and w['water_sha256']=='02a8d34a68d6fda12e92fd944c34364440a45d00046897bb6b7f402742427c5b'
targets=['water-changes','water-archived-tower','ipf-return-ordinary','ipf-return-utm']+['water-updated-FS-'+n for n in ('094','185','186','191','192')]
for t in targets:
 names=[str(w)+'-'+t+'.png' for w in widths]
 assert all(n in x and n in y for n in names)
 print('TARGET',t,sum(x[n]==y[n] for n in names))
n,=[k for k in y if 'water-updated-FS-186' in k and y[k]!=x.get(k)]
print('TARGET',n)
from PIL import ImageChops
left=Image.open(a.parent/'water'/n).convert('RGB')
right=Image.open(b/'water'/n).convert('RGB')
print('TARGET',left.size,right.size,ImageChops.difference(left,right).getbbox())
board=Image.new('RGB',(1240,790),'white')
for i,im in enumerate([left,right]):
 im.thumbnail((618,788))
 board.paste(im,(620*i,0))
buf=io.BytesIO()
board.save(buf,format='JPEG',quality=78)
data=base64.b64encode(buf.getvalue()).decode()
for i in range(0,len(data),1900): print("SCREEN",data[i:i+1900])
print("CHECKED",expected['product.js'],len(visits),len(data))
