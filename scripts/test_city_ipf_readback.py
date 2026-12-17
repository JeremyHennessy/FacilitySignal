from PIL import Image,ImageChops
from pathlib import Path
import io,os,base64
a,b=[Image.open(next(Path(os.environ['RUNNER_TEMP']+'/check').rglob('768-tag-'+i+'.png'))).convert('RGB') for i in ('True','False')]
print("COMPARE",ImageChops.difference(a,b).getbbox())
board=Image.new('RGB',(980,620),'white')
for i,im in enumerate([a,b]):
 im.thumbnail((490,620))
 board.paste(im,(490*i,0))
buf=io.BytesIO()
board.save(buf,format='JPEG',quality=80)
data=base64.b64encode(buf.getvalue()).decode()
for i in range(0,len(data),1900): print("SCREEN",data[i:i+1900])
print("CHECKED",len(data))
