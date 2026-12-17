"""Check the scoped public HWLQ11 portable export against the sealed Pages TAR.
Usage: python <this script> artifact.tar downloaded-links.csv
"""
import csv,hashlib,io,json,tarfile,urllib.parse as u
import sys
archive, export = sys.argv[1:]
with tarfile.open(archive) as t:
 m=json.load(t.extractfile('./web/cms-qcor-extension/manifest.json'))
 props=m['sources']['FS-031']
 groups=[]
 for pin,v in m['shards'].items():
  if not pin.startswith('FS-031-'): continue
  b=t.extractfile(f'./web/cms-qcor-extension/shards/{pin}.json').read()
  assert len(b)==v['bytes'] and hashlib.sha256(b).hexdigest()==v['sha256']
  table=json.loads(b)
  assert table['bucket']==pin
  if '10G087' in table['records']: groups.append((pin,table['records']['10G087']['rows']))
 assert len(groups)==1
 pin,group=groups[0]
 expected=[(str(i),e,d,k) for i,e,d,k in group if (e,d)==('HWLQ11','2025-07-30')]
 payload=open(export,'rb').read()
 rr=list(csv.DictReader(io.StringIO(payload.decode('utf-8-sig'),newline='')))
 assert expected==[tuple(r[f] for f in props['fields']) for r in rr]
 for r in rr:
  assert r['source_id']=='FS-031' and r['source_ccn']=='10G087' and r['source_state']=='' and r['source_sha256']==props['source_sha256'] and r['source_capture']==props['source_capture']
  for field in ['exact_group_url','exact_observation_url']:
   link=u.urlsplit(r[field])
   assert (link.scheme,link.netloc,link.path)==('https','jeremyhennessy.github.io','/FacilitySignal/product/')
   q=u.urlsplit(link.fragment)
   assert q.path=='additional-regulatory'
   param=dict(u.parse_qsl(q.query,strict_parsing=True))
   wanted=dict(sid='FS-031',ccn='10G087',event='HWLQ11',date='2025-07-30',edition=props['source_sha256'])
   if field=='exact_observation_url': wanted['observation']=r['source_ordinal']
   assert param==wanted and len(u.parse_qsl(q.query,strict_parsing=True))==len(wanted)
 print(pin,len(rr),'original rows, six exact URLs,',hashlib.sha256(payload).hexdigest())
