"""Read-only derivative of verified NYC institutional evidence, retaining original scopes."""
from contextlib import closing
from datetime import datetime,timezone
from io import BytesIO
from zipfile import ZipFile

from build_combined import require
from scripts import deliver_property_history as delivery
from scripts import institutional_property as prop

water = prop.prior
w = prop.w
# No owners, applicant information, contact fields, device serials, job descriptions or geometry.
FIELDS = {
    'FS-188':'bin base_bbl construction_year',
    'FS-189':'bbl bldgclass landuse ownertype lotarea bldgarea areasource numbldgs numfloors assessland assesstot '
             'exempttot yearbuilt yearalter1 yearalter2 firm07_flag pfirm15_flag version',
    'FS-190':'property_id report_year year_ending primary_property_type number_of_buildings property_gfa_self_reported '
             'metered_areas_water water_use_all_water_sources indoor_water_use_all_water energy_star_score '
             'site_eui_kbtu_ft site_energy_use_kbtu electricity_use_grid_purchase_1 natural_gas_use_kbtu '
             'district_steam_use_kbtu district_chilled_water_use district_hot_water_use_kbtu '
             'fuel_oil_1_use_kbtu fuel_oil_2_use_kbtu fuel_oil_4_use_kbtu fuel_oil_5_6_use_kbtu diesel_2_use_kbtu '
             'direct_ghg_emissions_metric net_emissions_metric_tons hospital_general_medical hospital_general_medical_1 '
             'hospital_general_medical_2 hospital_general_medical_3 hospital_general_medical_4 hospital_general_medical_6 '
             'hospital_general_medical_9 hospital_general_medical_10 senior_living_community_gross',
    'FS-191':'report_type pressure_type inspection_type inspection_date defects_exist report_status',
    'FS-192':'job_filing_number sequence_number filing_reason work_type permit_status approved_date issued_date '
             'expired_date estimated_job_costs',
    'FS-193':'job_filing_number filing_date filing_type filing_status job_status building_use_type general_wiring '
             'lighting_work hvac_wiring boiler_burner_wiring existing_meters new_meters remove_meters total_meters '
             'permit_issued_date job_start_date completion_date'
}
HEADERS = {k:v.split() for k,v in FIELDS.items()}


class Reader(delivery.Store):
    def create(self,*args,**kwargs):
        raise ValueError('read only')


def data(env):
    policy = prop.scope()
    with closing(water.Reader(env)) as store:
        old = water.read(store,policy['source_sha256'],policy['receipt_sha256'])
    raw,_ = water.evaluate(old)
    require(w.city.digest(raw)==policy['site_projection'],'water edition')
    return w.decode(raw)


def evaluate(base,records,views):
    scope = prop.scope()
    require(w.city.digest(w.encode(base))==scope['site_projection'] and set(views)==set(records)==set(HEADERS),
            'all six qualifying records and original site edition')
    groups = base['properties']
    summary = base['summary']
    base['parcels'] = {}
    for source,fields in HEADERS.items():
        definition = scope['datasets'][source]
        require(set(fields)<=set(definition['selected']), 'reviewed fields')
        edition = views[source]
        view = edition['view']
        prop.verify_view(source,view,definition)
        base['sources'][source] = dict(dataset=view['dataset'],url=definition['url'],
            rows_updated_utc=datetime.fromtimestamp(view['rowsUpdatedAt'],timezone.utc).isoformat(),
            finished=edition['finished'],pages=[page['sha256'] for page in edition['pages']])
        base['definitions'][source] = dict(name=view['name'],agency=view['attribution'],
            frequency=view['publisher_notes']['Update']['Update Frequency'],
            labels={f['fieldName']:f['name'] for f in definition['fields'] if f['fieldName'] in fields},
            fields={f['fieldName']:f['description'] for f in definition['fields'] if f['fieldName'] in fields})
        base['columns'][source] = ['row',*fields]
        summary['records'][source] = len(records[source])
        seen = set()
        for key,row in records[source]:
            require(row['source_row'] not in seen,'duplicated municipal observation')
            seen.add(row['source_row'])
            v = water.public_row(row,fields)
            if source=='FS-189':
                require(key not in base['parcels'] and prop.key_value(row['bbl'])==key,'one lot')
                base['parcels'][key] = [v]
            else:
                groups[key].setdefault(source,[]).append(v)
    endorsed = [k for k,g in groups.items() if g.get('FS-188')]
    require(land := {k.split('/')[1] for k in endorsed},'building corroboration')
    require(land==set(base['parcels']) and len(endorsed)==summary['records']['FS-188']
            and all(k in endorsed or not set(g)&set(HEADERS) for k,g in groups.items()),'building-lot provenance')
    summary.update(verified_building_lots=len(endorsed),unique_parcels=len(land),
                   properties_with_records=sum(bool(g) for g in groups.values()))
    raw = w.encode(base)
    require(len(raw)<12_000_000,'restricted projection bound')
    return raw,summary


def replay(env,source,receipt):
    base = data(env)
    with closing(Reader(env)) as store:
        store.cohort = w.encode(sorted(base['properties']))
        store.bind(source)
        proved = delivery.verify(store,receipt)
        require(not proved['summary']['held'],'property evidence on hold')
        before = store.head(store.obj)
        require(0<before['bytes']<=65_000_000,'property evidence size')
        buf = bytearray()
        for part in store.chunks(store.obj,before['etag']):
            buf.extend(part)
            require(len(buf)<=before['bytes'],'source grew')
        require(len(buf)==before['bytes'] and store.head(store.obj)==before and w.city.digest(buf)==source,
                'source bytes')
        linked,summary = prop.reconcile(buf,store.cohort)
        require(w.city.digest(linked)==proved['linked_sha256'] and summary==proved['summary'],'property history replay')
        delivery.read_small(store,store.complete,receipt)
        store.private()
    with ZipFile(BytesIO(buf)) as archive:
        views = w.decode(archive.read('manifest.json'))['sources']
    return evaluate(base,w.decode(linked)['records'],views)


def measure(env):
    raw,summary = replay(env,env['EXPECTED_PROJECTION'],env['EXPECTED_RECEIPT'])
    return dict(status='VERIFIED_PRIVATE_EVALUATION',summary=summary,sha256=w.city.digest(raw),bytes=len(raw),
                public_serving=False,azure_writes=0,public_rows=0,publisher_downloads=0)
