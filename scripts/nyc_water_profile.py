"""Bound the private scope with anonymous publisher aggregates, never facility rows."""
import json
from urllib.parse import urlencode
from scripts.nyc_building_water import download, SOURCES

# Latest observed sample on 14 December was 15 October. Leave the partial month out.
WINDOW = "sampledatetime >= '2026-09-01T00:00:00.000' AND sampledatetime < '2026-10-01T00:00:00.000'"
FILTERS = {'FS-182':"facgroup = 'HEALTH CARE'", 'FS-184':WINDOW}


def path(source, params):
    return '/resource/' + SOURCES[source] + '.json?' + urlencode(params)


def query(source, fields, offset, limit=25000):
    args = {'$select':':id as source_row,' + ','.join(fields), '$order':':id',
            '$limit':str(limit), '$offset':str(offset)}
    if source in FILTERS:
        args['$where'] = FILTERS[source]
    return path(source, args)


def profile():
    from pathlib import Path
    scope = json.loads(Path('research/nyc_institutional_water_scope_20261214.json').read_bytes())
    errors = []
    for source, items in scope['datasets'].items():
        try:
            selected = items['selected']
            sample = json.loads(download(query(source, selected, 0, 10), 200000))
            if len(sample) != 10 or any(set(r)-set(selected)-{'source_row'} for r in sample):
                raise ValueError('source projection')
            if source == 'FS-184':
                detail = json.loads(download(path(source,{'$select':'count(*) as observations,count(distinct sampleid) as samples',
                                                         '$where':WINDOW}), 2000))
                print('CONTRACT September distribution', detail)
                if int(detail[0]['observations']) == 0:
                    raise ValueError('empty September')
            print('CONTRACT', source, len(sample), 'accepted')
        except (OSError, ValueError, KeyError) as exc:
            errors.append([source, type(exc).__name__, getattr(exc, 'code', None)])
    if errors:
        raise SystemExit(str(errors))


if __name__ == '__main__':
    profile()
