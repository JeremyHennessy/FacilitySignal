"""NYC institutional property source identities. Allow field definitions and counts only on PRs."""
import json
from pathlib import Path
from urllib.parse import urlencode
import os

from scripts import nyc_building_water as city

SOURCES = {'FS-188':'3g6p-4u5s','FS-189':'64uk-42ks','FS-190':'5zyy-y8am',
           'FS-191':'52dp-yji6','FS-192':'rbx6-tga4','FS-193':'dm9a-ab7w'}


def path(source,params):
    return '/resource/'+SOURCES[source]+'.json?'+urlencode(params)


def describe(source):
    return city.describe(source, registry=SOURCES)


def review(out):
    if os.environ.get('GITHUB_EVENT_NAME')!='pull_request' or 'AZURE_STORAGE_KEY' in os.environ:
        raise ValueError('public qualification only')
    out.mkdir()
    for source in SOURCES:
        try:
            view = describe(source)
            with (out/(source+'.json')).open('x') as f:
                json.dump(view,f,ensure_ascii=False,indent=2)
            line, = json.loads(city.download(path(source,{'$select':'count(*) as observations'}),2048))
            print(source, 'published columns',len(view['fields']),'source observations',int(line['observations']))
        except Exception as e:
            print('Held',source,type(e).__name__,getattr(e,'code',None))
    if len(list(out.glob('*.json')))!=len(SOURCES):
        raise ValueError('metadata incomplete')


if __name__=='__main__':
    review(Path(os.environ['RUNNER_TEMP'])/'property-review')
