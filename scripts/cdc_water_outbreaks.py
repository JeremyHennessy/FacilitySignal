"""FS-195. CDC NORS waterborne outbreaks. Each source row remains one reported outbreak."""
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.parse import urlencode

from build_combined import require

ID = '5xkq-dg7x'
ROOT = 'https://data.cdc.gov'
VIEW = ROOT+'/api/views/'+ID
LINK = ROOT+'/Foodborne-Waterborne-and-Related-Diseases/NORS/'+ID+'/about_data'
COLUMNS = ('year','primary_mode','etiology','etiology_status','setting','water_exposure','water_type','state')
QUERY = {'$where':"primary_mode='Water'",'$select':','.join(COLUMNS),'$order':':id','$limit':5000}
URL = ROOT+'/resource/'+ID+'.json?'+urlencode(QUERY)
REV = 1734724660
N = 3106
PUBLISHER = 'Centers for Disease Control and Prevention'


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError('Unexpected CDC redirect')


def digest(raw):
    return sha256(raw).hexdigest()


def fetch(url):
    require('AZURE_STORAGE_KEY' not in os.environ and url in (VIEW,URL),'credential-free CDC source')
    with build_opener(Direct).open(Request(url,headers={'Accept':'application/json','User-Agent':'FacilitySignal CDC research'}),timeout=75) as r:
        raw = r.read(5_000_001)
        require(r.status==200 and r.geturl()==url and 0<len(raw)<=5_000_000, 'CDC source response')
        return json.loads(raw), digest(raw)


def view():
    obj,pin = fetch(VIEW)
    require(obj['id']==ID and obj['licenseId']=='USGOV_WORKS' and obj['attribution']==PUBLISHER
            and obj['name']=='NORS' and obj['rowsUpdatedAt']==REV,'NORS origin, licensing and edition')
    fields = {r['fieldName']:r for r in obj['columns']}
    mode = fields['primary_mode']['cachedContents']
    require(len(fields)==19 and int(mode['non_null'])==66713 and
            [int(x['count']) for x in mode['top'] if x['item']=='Water']==[N],'water scope')
    return dict(dictionary={k:[fields[k]['dataTypeName'],fields[k]['description']] for k in COLUMNS},
                metadata_sha256=pin,license_id=obj['licenseId'],rows_updated=obj['rowsUpdatedAt'])


def classify(etiology,status):
    organisms = [s.strip() for s in (etiology or '').split(';')]
    labels = [s.strip().lower() for s in (status or '').split(';')]
    positions = [i for i,s in enumerate(organisms) if re.match(r'^Legionella\b',s,re.I)]
    if not positions:
        return None
    if len(organisms)!=len(labels):
        return 'unresolved'
    values = {labels[i] for i in positions}
    return next(iter(values)) if len(values)==1 and values<={'confirmed','suspected'} else 'unresolved'


def summarize(rows):
    years,exposures,types,settings,labels = (Counter() for _ in range(5))
    total,areas,legionella_areas,clinical,annual = (Counter() for _ in range(5))
    for i,entry in enumerate(rows,1):
        require(len(entry)==len(COLUMNS)+1 and int(entry[0])==i and all(
                v is None or type(v) is str and len(v)<2000 and not re.search(r'[<>@\x00-\x1f]',v)
                for v in entry[1:]),'CDC retained columns')
        _,year,mode,etiology,status,setting,exposure,water,state = entry
        require(mode=='Water' and re.fullmatch('[0-9]{4}',year) and 1900<=int(year)<=2024,'waterborne onset year')
        total[year] += 1
        areas[state or 'Unreported'] += 1
        group = classify(etiology,status)
        if group is None:
            continue
        years[year] += 1
        legionella_areas[state or 'Unreported'] += 1
        venues = {k.strip() for k in (setting or '').split(';')}
        matches = venues & {'Hospital','Long-term care/nursing home/assisted living facility','Assisted Living/Rehab'}
        if matches:
            clinical.update(matches)
            annual[year] += 1
        exposures[exposure or 'Unreported'] += 1
        types[water or 'Unreported'] += 1
        settings[setting or 'Unreported'] += 1
        labels[group] += 1
    count = sum(years.values())
    require(len(rows)==N and count>0 and all(sum(b.values())==count for b in (labels,exposures,types,settings,legionella_areas)),
            'one count per outbreak')
    return dict(waterborne=len(rows),water_by_onset=total,legionella=count,legionella_by_onset=years,
                exposure=exposures,water_type=types,setting=settings,etiology_status=labels,
                area=areas,legionella_by_area=legionella_areas,clinical_settings=clinical,
                clinical_by_onset=annual,clinical_outbreaks=sum(annual.values()),
                confirmed_facility_links=0,public_rows=0)


def acquire():
    start=view()
    data, pin=fetch(URL)
    require(isinstance(data,list) and len(data)==N and all(set(r)<=set(COLUMNS) for r in data),'CDC columns')
    result=[[str(i),*(row.get(k) for k in COLUMNS)] for i,row in enumerate(data,1)]
    end=view()
    require(start['dictionary']==end['dictionary'],'definition change')
    return result,dict(**start,retained_sha256=digest(json.dumps(result,ensure_ascii=True,separators=(',',':')).encode()),source='FS-195',url=URL,about=LINK,attribution=PUBLISHER,
                       selected_response_sha256=pin,retrieved_at=datetime.now(timezone.utc).isoformat())


if __name__=='__main__':
    rows,source = acquire()
    result = dict(summary=summarize(rows),source=source)
    target=Path(os.environ['RUNNER_TEMP'])/'nors-screen.json'
    with target.open('x') as f:
        json.dump(result,f,sort_keys=True)
