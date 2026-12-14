"""Admit one explicitly measured derivative. Never copy source projections or private link records."""
import json
import os

from build_combined import require, sha
from scripts import snf_expense_admission as prior
from scripts import water_projection as projection
from scripts import medical_property_projection as history

w = projection.w
ROOT = w.ROOT
POLICY = 'research/water_evidence_admission_20261214.json'
DECISION = '8a93b629b04e3cfd5997084cf785d8b5d6a8fbff9e0b39d219e6a230737cf4d2'
DIGEST = '2044e2a4d1ee3f8fb16d92f728cde8b181ab28859f40c80e11efae6903bdc6fc'
DIRECTORY = 'web/institutional-water/'
PATH = DIRECTORY+'evidence.json'
ORIGIN = 'verified-institutional-water'
FILE = dict(path=PATH,bytes=5682108,sha256=DIGEST,origin=ORIGIN)


def policy(root=ROOT):
    path = root/POLICY
    require(path.is_file() and not path.is_symlink() and sha(path)==DECISION,'water admission decision')
    approval = w.decode(path.read_bytes())
    c,d = approval['parent_proofs']
    parent = history.prop.scope()
    require(approval['property_policy']==history.prop.PIN and parent['site_projection']==d['evaluation']['sha256']
            and parent['source_sha256']==d['source_sha256'] and parent['receipt_sha256']==d['receipt_sha256']
            and d['policy']==w.PIN and d['verified'] is True and not d['summary']['held'] and d['new_objects']==0
            and c['job']=='deliver' and c['new_objects']==3 and d['evaluation']['status']=='VERIFIED_PRIVATE_EVALUATION'
            and dict(c,job='readback',new_objects=0,evaluation=d['evaluation'])==d,'parent water qualification')
    a,b = approval['proofs']
    measure = b['evaluation']
    require(approval['source_policy']==w.PIN and approval['path']==PATH and approval['raw_publication'] is False and
            approval['limited_factual_derivative'] is True and a['job']=='deliver' and a['new_objects']==3 and
            b['job']=='readback' and b['new_objects']==0 and b['verified'] is True and
            dict(a,job='readback',new_objects=0,evaluation=measure)==b and b['policy']==history.prop.PIN and
            b['origin_run']==b['verification_run'] and b['origin_commit']==b['verification_commit'] and
            not b['summary']['held'] and b['summary']['public_rows']==0 and b['summary']['public_serving'] is False
            and measure['status']=='VERIFIED_PRIVATE_EVALUATION' and measure['public_serving'] is False and
            measure['azure_writes']==measure['publisher_downloads']==measure['public_rows']==0 and
            measure['sha256']==DIGEST and measure['bytes']==FILE['bytes'] and
            measure['summary']['sites']==239 and measure['summary']['incidence']==650 and
            measure['summary']['distribution']==18152 and set(measure['summary']['records'])==(set(projection.HEADERS)|set(history.HEADERS))-{'FS-184'},
            'ineligible private water receipt')
    return b


def lineage(proof):
    return dict(scope_sha256=w.PIN,property_scope=history.prop.PIN,decision_sha256=DECISION,source_receipt=proof['receipt_sha256'],
                projection_sha256=DIGEST,summary=proof['evaluation']['summary'])


def validate(raw):
    require(len(raw)==FILE['bytes'] and w.city.digest(raw)==DIGEST,'water evidence byte mismatch')
    doc = w.decode(raw)
    summary = policy()['evaluation']['summary']
    require(doc['version']==1 and doc['summary']==summary and set(doc['sources'])==set(w.ORDER)|set(history.HEADERS)
            and len(doc['sites'])==summary['sites'] and len(doc['properties'])==summary['properties']
            and len(doc['distribution'])==summary['distribution'] and doc['directories']==w.directory()[1],
            'water projection census')
    require(doc['incidence']['source']=='FS-187' and len(doc['incidence']['series']['national']['rows'])==26
            and len(doc['incidence']['series']['jurisdictions']['rows'])==624,'CDC scopes')
    require(len(doc['parcels'])==summary['unique_parcels'] and
            sum('FS-188' in g for g in doc['properties'].values())==summary['verified_building_lots'],
            'building and tax lot census')
    for id,fields in {**projection.HEADERS,**history.HEADERS}.items():
        require(doc['columns'][id]==['row',*fields], 'scope drift')
    for field in ('citation_text','device_number','ownername','comments','sampleid','opname'):
        require(not any(field in group for group in doc['columns'].values()),'private field')
    return doc


def check_manifest(m,required=False):
    entries = [x for x in m['files'] if x['origin']==ORIGIN or x['sha256']==DIGEST or
               x['path'].startswith((DIRECTORY,'product/institutional-water/')) or
               x['path'].split('/')[-1] in (projection.delivery.SOURCE,projection.delivery.LINKED,history.delivery.SOURCE,history.delivery.LINKED)]
    if not entries and 'water_evidence' not in m and not required:
        return False
    proof = policy()
    parent = history.prop.scope()
    parent_proof = w.decode((ROOT/POLICY).read_bytes())['parent_proofs'][1]
    require(entries==[FILE] and m.get('water_evidence')==lineage(proof) and prior.check_manifest(m,required=True)
            and all(x['sha256'] not in (proof['source_sha256'],proof['linked_sha256'],parent['source_sha256'],parent['site_projection'],parent_proof['linked_sha256']) for x in m['files']),
            'water evidence manifest scope')
    return True


def append_projection(out,root,m):
    env = os.environ
    projection.delivery.archive.run_key(env)
    require(env.get('GITHUB_WORKFLOW_REF')==
            'JeremyHennessy/FacilitySignal/.github/workflows/regulatory-pages-deployment.yml@refs/heads/main' and
            env.get('GITHUB_EVENT_NAME') in ('push','workflow_dispatch') and env.get('GITHUB_JOB')=='prepare',
            'trusted preparation only')
    proof = policy(root)
    dest = out/DIRECTORY
    require(root.resolve()==ROOT and not out.resolve().is_relative_to(ROOT) and not out.is_symlink()
            and not (out/'web').is_symlink() and not dest.exists() and not dest.is_symlink()
            and not (root/DIRECTORY).exists() and not check_manifest(m),'separate water runtime')
    m['files'].append(dict(FILE))
    m['water_evidence'] = lineage(proof)
    check_manifest(m,required=True)
    raw,summary = history.replay(env,proof['source_sha256'],proof['receipt_sha256'])
    require(summary==proof['evaluation']['summary'],'replayed public projection')
    validate(raw)
    dest.mkdir()
    with (out/PATH).open('xb') as f:
        f.write(raw)
    require(sha(out/PATH)==DIGEST,'published evidence')
    m['runtime_files'] += 1
    m['runtime_bytes'] += len(raw)
