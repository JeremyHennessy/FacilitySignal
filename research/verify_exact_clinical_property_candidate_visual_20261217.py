"""Exact #770-to-#771 visual difference. Local approved candidate ZIPs only."""
import hashlib,json,sys
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from PIL import Image,ImageChops

def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

p,q=sys.argv[1:]
assert (sha(p),sha(q))==('6447dd6fec3d65c3d658537a03e01cfe873d58331ffcf1bc6a5c3ff6c08f7d8f','81c0a3a1717637988547132e04a66da710ad0024846f79e00a807c6fc12ee2f5')
with ZipFile(p) as a, ZipFile(q) as b:
    assert a.testzip() is None and b.testzip() is None
    A,B=(set(z.namelist()) for z in (a,b))
    assert A==B and len(A)==1905
    r,s=(json.loads(z.read('report.json')) for z in (a,b))
    assert s['status']=='PASS' and s['mode']=='candidate'
    assert s['widths']==[390,768,1024,1440,1920,2560,3440]
    assert len(s['layout_checks'])==3754
    for k in ('hospital_water_guidance_checks','hospital_qcor_checks','system_checks'):
        assert len(s[k])==7 and s[k]==r[k],k
    assert all(x['exact_infection_dossier_return'] for x in s['hospital_water_guidance_checks'])
    same=0
    details=[]
    for n in sorted(A-{'report.json'}):
        aa,bb=a.read(n),b.read(n)
        if aa==bb:
            same+=1
            continue
        x,y=(Image.open(BytesIO(v)).convert('RGB') for v in (aa,bb))
        assert x.size==y.size,n
        crop=ImageChops.difference(x,y).getbbox()
        count=maximum=0
        if crop:
            for aa,bb in zip(x.crop(crop).get_flattened_data(),y.crop(crop).get_flattened_data()):
                if aa!=bb:
                    count+=1
                    maximum=max(maximum,max(abs(i-j) for i,j in zip(aa,bb)))
        details.append({'name':n,'count':count,'max_channel_delta':maximum})
    assert (same,len(details),sum(d['count'] for d in details),max(d['max_channel_delta'] for d in details))==(1873,31,452,3)
    print(json.dumps({'byte_identical_pngs':same,'comparison':details},indent=2))
