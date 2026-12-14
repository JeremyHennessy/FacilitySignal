"""FS-194. Resolve NYC City Record publication keys and retain publisher definitions, not contacts."""
from pathlib import Path
import json
import os
import re
from urllib.parse import urlencode

from build_combined import require
from scripts import nyc_building_water as city

ID = 'dg92-zbpx'
KEYS = ('20260309026','20260618001','20260624027')


def describe():
    v = city.describe('FS-194', {'FS-194':ID})
    require(v['name']=='City Record Online', 'unexpected publication')
    return v


def query(params):
    raw = city.download('/resource/'+ID+'.json?'+urlencode(params),1_000_000)
    rows = json.loads(raw)
    require(type(rows) is list and len(rows)<=1000,'CROL result limit')
    return rows, city.digest(raw)


def column(fields, options):
    match = [f for f in fields if re.sub(r'[^a-z0-9]','',f) in options and re.fullmatch('[a-z_0-9]+',f)]
    return match[0] if len(match)==1 else None


def measure():
    view = describe()
    terms = {x['fieldName']:x['dataTypeName'] for x in view['fields']}
    key = column(terms,['requestid','requestnumber'])
    agency = column(terms,['agencyname','agency'])
    result = dict(view=view)
    if agency:
        names,digest = query({'$select':agency+',count(*) as n','$group':agency,'$order':'count(*) desc','$limit':1000})
        result.update(agency_counts=[r for r in names if 'hospital' in r.get(agency,'').casefold()],agency_sha256=digest)
    if key:
        value = ','.join(KEYS if terms[key]=='number' else ["'"+k+"'" for k in KEYS])
        columns = [f for f in terms if re.sub('[^a-z0-9]','',f) in (
            'requestid','requestnumber','agencyname','sectionname','shorttitle','startdate','enddate',
            'categorydescription','pinnumber','duedate','bidduedate','typeofnoticedescription','noticetype')]
        rows,digest = query({'$select':','.join(columns),'$where':key+' in ('+value+')','$order':key,'$limit':12})
        require(all(str(r.get(key)) in KEYS for r in rows),'unexpected record')
        result.update(witnesses=rows,witness_sha256=digest)
    return result


if __name__=='__main__':
    require('AZURE_STORAGE_KEY' not in os.environ, 'no storage credentials')
    with (Path(os.environ['RUNNER_TEMP'])/'city-record-fields.json').open('x') as f:
        json.dump(measure(),f,sort_keys=True,indent=2)
