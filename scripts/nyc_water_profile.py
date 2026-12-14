"""Reproducible public Socrata projection and institution/month filters."""
from urllib.parse import urlencode
from scripts.nyc_building_water import SOURCES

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
