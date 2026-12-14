"""Measurement of a field-limited factual derivative. No storage writes or publisher I/O."""
from collections import Counter
import re

from build_combined import require
from scripts import institutional_water as w
from scripts import deliver_institutional_water as delivery

# Scope is institutional, limited to named City site classes and matching property keys.
# The City submits factual structured columns. Omit narratives, people and device IDs.
FIELDS = {
    'FS-094': 'system_id date_registered activeequipment sampledates',
    'FS-095': 'system_id inspection_date inspection_type violation_code law_section violation_type',
    'FS-183': 'activity_type activity_year status number_of_dwt compliance_year date_of_occurrence violation_code law_section',
    'FS-185': 'requestid applicationid requesttype status issuedate expirationdate primaryfuel secondaryfuel quantity',
    'FS-186': 'device_type device_status status_date equipment_type periodic_report_year cat1_report_year cat1_latest_report_filed cat5_latest_report_filed periodic_latest_inspection',
    'FS-184': 'sampledatetime borough sample_type analyte final units resultstatus',
}
SITE = 'uid facname address boro zipcode facsubgrp factype capacity captype datasource overagency optype'.split()
HEADERS = {k:v.split() for k,v in FIELDS.items()}


class Reader(delivery.Store):
    def create(self,*args,**kwargs):
        raise ValueError('read only')


def read(store,source,receipt):
    store.bind(source)
    checked = delivery.verify(store, receipt)
    require(checked['source_sha256']==source and checked['receipt_sha256']==receipt,'verified archive')
    before = store.head(store.reserved)
    require(0<before['bytes']<32_000_000,'link size')
    raw = bytearray()
    for part in store.chunks(store.reserved,before['etag']):
        raw.extend(part)
        require(len(raw)<=before['bytes'],'link size drift')
    require(store.head(store.reserved)==before and len(raw)==before['bytes'] and
            w.city.digest(raw)==checked['linked_sha256'],'link bytes')
    delivery.read_small(store,store.complete,receipt)
    store.private()
    doc = w.decode(raw)
    require(doc['source_zip']==source and doc['contract']==w.PIN and doc['summary']==checked['summary'],'edition')
    return doc


def clean(value):
    require(value is None or (type(value) is str and len(value)<=20000 and
            not re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f@]|<[a-zA-Z!/]',value)), 'unexpected identifying content')
    return value


def public_row(row, fields):
    return [row['source_row'],*[clean(row.get(k)) for k in fields]]


def organization(label):
    if not label or len(label)>180:
        return None
    # Withhold names without an explicit institutional designator.
    if not re.search(r'\b(?:INC|LLC|CORP|CORPORATION|HOSPITALS?|NURSING HOME|HEALTH SYSTEM|MEDICAL CENTER|UNIVERSITY|AUTHORITY|FOUNDATION|LTD)\b',label,re.I):
        return None
    if re.search(r'(?:\d{3}[- .]\d{3}[- .]\d{4}|@|\bM\.?D\.?\b)',label,re.I):
        return None
    return clean(label)


CLASSES = {('HOSPITALS AND CLINICS','ACUTE CARE HOSPITAL'),('HOSPITALS AND CLINICS','HOSPITAL'),
           ('RESIDENTIAL HEALTH CARE','NURSING HOME')}


def evaluate(data):
    policy = w.scope()
    require(data['contract']==w.PIN and not data['summary']['held'] and data['incidence']
            and set(data['provenance'])==set(w.ORDER),'all source editions required for this evaluation')
    sites, groups = [], {}
    for item in data['care_sites']:
        r = item['site']
        if (r.get('facsubgrp'),r.get('factype')) not in CLASSES:
            continue
        key = w.property_key(r,'FS-182')
        require(key==item['property_key'] and r.get('facname'),'city site key')
        sites.append([*public_row(r,SITE),organization(r.get('opname')),key,item['address_candidates']])
        if key:
            groups[key] = {}
    counts = Counter()
    for key in groups:
        for source, batch in data['properties'][key]['records'].items():
            require(source in HEADERS and source!='FS-184' and batch,'building records only')
            require(all(w.property_key(r,source)==key for r in batch),'inconsistent property relationship')
            groups[key][source] = [public_row(r,HEADERS[source]) for r in batch]
            counts[source] += len(batch)
    distribution = [public_row(r,HEADERS['FS-184']) for r in data['distribution']]
    require(sites and groups and distribution and counts['FS-094'] and counts['FS-095'],'empty evidence')
    headers = {'FS-182':['row',*SITE,'reported_organization','bin_bbl','address_candidates'],
               **{k:['row',*fields] for k,fields in HEADERS.items()}}
    definitions = {}
    for source, rule in policy.items():
        fields = [f['fieldName'] for f in rule['fields']]
        definitions[source] = dict(name=rule['name'],agency=rule['attribution'],
                                   frequency=rule['publisher_notes']['Update']['Update Frequency'],
                                   fields={f:rule['fields'][fields.index(f)]['description'] for f in headers[source] if f in fields})
    summary = dict(sites=len(sites),properties=len(groups),properties_with_records=sum(bool(g) for g in groups.values()),
                   address_matches=sum(bool(s[-1]) for s in sites),institutional_operators=sum(bool(s[-3]) for s in sites),
                   records=dict(counts),distribution=len(distribution),
                   incidence=sum(len(x['rows']) for x in data['incidence']['series'].values()))
    raw = w.encode(dict(version=1,columns=headers,sources=data['provenance'],definitions=definitions,
                        directories=data['directories'],sites=sites,properties=groups,distribution=distribution,
                        incidence=data['incidence'],summary=summary))
    require(len(raw)<12_000_000,'projection bound')
    return raw,summary


def measure(env):
    from contextlib import closing
    store = Reader(env)
    with closing(store):
        data = read(store,env['EXPECTED_PROJECTION'],env['EXPECTED_RECEIPT'])
    if data['summary']['held']:
        return dict(status='HELD',held=data['summary']['held'],public_serving=False)
    raw, summary = evaluate(data)
    return dict(status='VERIFIED_PRIVATE_EVALUATION',summary=summary,sha256=w.city.digest(raw),
                bytes=len(raw),public_serving=False,azure_writes=0,public_rows=0,publisher_downloads=0)
