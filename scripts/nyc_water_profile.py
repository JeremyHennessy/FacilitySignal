"""Bound the private scope with anonymous publisher aggregates, never facility rows."""
import json
from urllib.parse import urlencode
from scripts.nyc_building_water import download, SOURCES

PARAMS = {
    'FS-094': {'$select': 'count(*) as total,count(distinct system_id) as systems,count(sampledates) as with_dates,count(bbl) as with_lot,count(bin) as with_bin'},
    'FS-095': {'$select': 'count(*) as total,count(violation_code) as coded,count(distinct system_id) as systems,min(inspection_date) as from_date,max(inspection_date) as through_date'},
    'FS-182': {'$select': 'facgroup,count(*) as total,count(bin) as with_bin,count(bbl) as with_lot', '$group':'facgroup'},
    'FS-183': {'$select': 'activity_type,count(*) as total,count(violation_code) as coded', '$group':'activity_type'},
    'FS-184': {'$select': 'borough,count(*) as total,min(sampledatetime) as from_date,max(sampledatetime) as through_date',
               '$where': "sampledatetime >= '2026-11-01T00:00:00.000' AND sampledatetime < '2026-12-01T00:00:00.000'", '$group':'borough'},
    'FS-185': {'$select': 'requesttype,count(*) as total,count(bin) as with_bin,count(quantity) as with_quantity', '$group':'requesttype'},
    'FS-186': {'$select': 'device_type,count(*) as total,count(bin) as with_bin,count(bbl) as with_lot', '$group':'device_type'}
}


def path(source, params):
    return '/resource/' + SOURCES[source] + '.json?' + urlencode(params)


def profile():
    errors = []
    for source, params in [('FS-184', {'$select':'sampledatetime','$order':'sampledatetime DESC','$where':'sampledatetime IS NOT NULL','$limit':'1'})]:
        try:
            raw = json.loads(download(path(source, params), 65_536))
            assert len(raw) == 1 and raw[0]['sampledatetime']
            print('CONTRACT', source, json.dumps(raw, sort_keys=True))
        except (OSError, ValueError, AssertionError) as exc:
            errors.append([source, type(exc).__name__, getattr(exc, 'code', None)])
    if errors:
        raise SystemExit(str(errors))


if __name__ == '__main__':
    profile()
