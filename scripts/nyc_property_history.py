"""NYC institutional property source identities. Allow field definitions and counts only on PRs."""
import json
from pathlib import Path
from urllib.parse import urlencode
import os
import re
from urllib.error import HTTPError

from scripts import nyc_building_water as city

SOURCES = {'FS-188':'u9wf-3gbt','FS-189':'64uk-42ks','FS-190':'5zyy-y8am',
           'FS-191':'52dp-yji6','FS-192':'rbx6-tga4','FS-193':'dm9a-ab7w'}


def path(source,params):
    return '/resource/'+SOURCES[source]+'.json?'+urlencode(params)


def describe(source):
    return city.describe(source, registry=SOURCES)


FIELDS = {
    'FS-188':'bin base_bbl doitt_id construction_year',
    'FS-189': 'bbl block lot borocode landuse ownertype bldgclass lotarea bldgarea areasource numbldgs numfloors '
              'assessland assesstot exempttot yearbuilt yearalter1 yearalter2 firm07_flag pfirm15_flag version',
    'FS-190': 'nyc_building_identification nyc_borough_block_and_lot report_year property_id parent_property_id '
              'year_ending primary_property_type primary_property_type_self number_of_buildings year_built '
              'property_gfa_self_reported metered_areas_water water_use_all_water_sources indoor_water_use_all_water '
              'energy_star_score site_eui_kbtu_ft site_energy_use_kbtu electricity_use_grid_purchase_1 '
              'natural_gas_use_kbtu district_steam_use_kbtu district_chilled_water_use district_hot_water_use_kbtu '
              'fuel_oil_1_use_kbtu fuel_oil_2_use_kbtu fuel_oil_4_use_kbtu fuel_oil_5_6_use_kbtu diesel_2_use_kbtu '
              'direct_ghg_emissions_metric net_emissions_metric_tons hospital_general_medical hospital_general_medical_1 '
              'hospital_general_medical_2 hospital_general_medical_3 hospital_general_medical_4 hospital_general_medical_6 '
              'hospital_general_medical_9 hospital_general_medical_10 senior_living_community_gross',
    'FS-191': 'bin_number report_type boiler_make boiler_model pressure_type inspection_type inspection_date '
              'defects_exist report_status',
    'FS-192': 'bin bbl job_filing_number work_permit sequence_number filing_reason work_type permit_status '
              'approved_date issued_date expired_date estimated_job_costs',
    'FS-193': 'bin gis_bbl job_filing_number filing_date filing_type filing_status job_status building_use_type '
              'general_wiring lighting_work hvac_wiring boiler_burner_wiring existing_meters new_meters '
              'remove_meters total_meters permit_issued_date job_start_date completion_date',
}
KEY = {'FS-188':'bin','FS-189':'bbl','FS-190':'nyc_building_identification','FS-191':'bin_number','FS-192':'bin','FS-193':'bin'}


def query(source,values,offset=0,limit=1000):
    field = KEY[source]
    group = ','.join(values if source in ('FS-188','FS-189','FS-191') else ["'"+v+"'" for v in values])
    return path(source,{'$select':':id as source_row,'+','.join(FIELDS[source].split()),'$where':field+' in ('+group+')',
                        '$order':':id','$limit':limit,'$offset':offset})


def review(out):
    if os.environ.get('GITHUB_EVENT_NAME')!='pull_request' or 'AZURE_STORAGE_KEY' in os.environ:
        raise ValueError('public qualification only')
    held=[]
    out.mkdir()
    for source in SOURCES:
        try:
            view = describe(source)
            with (out/(source+'.json')).open('x') as f:
                json.dump(view,f,ensure_ascii=False,indent=2)
            if source not in FIELDS:
                continue
            fields = FIELDS[source].split()
            assert set(fields)<={c['fieldName'] for c in view['fields']}
            field = KEY[source]
            text = 'length('+field+')=7' if source not in ('FS-188','FS-189','FS-191') else field+' > 1000000'
            sample = json.loads(city.download(path(source,{'$select':field,'$where':text,'$limit':10}),10000))
            values = [re.sub(r'\.0+$','',r[field]) for r in sample if re.fullmatch(r'[0-9]+(?:\.0+)?',r[field])]
            if not values:
                raise ValueError('No selectable numeric identity')
            rows = json.loads(city.download(query(source,values,0,20),200000))
            assert rows and all(re.sub(r'\.0+$','',r[field]) in values and r['source_row'] and set(r)<={'source_row',*fields} for r in rows)
            print(source,'selected fields',len(fields),'validated records',len(rows))
        except Exception as e:
            print('Held',source,type(e).__name__,getattr(e,'code',None),str(e)[:100])
            held.append(source)
            if isinstance(e,HTTPError):
                print('Endpoint feedback',e.read(240).decode(errors='replace'))
    if held:
        raise ValueError('Incomplete query coverage '+','.join(held))


if __name__=='__main__':
    review(Path(os.environ['RUNNER_TEMP'])/'property-review')
