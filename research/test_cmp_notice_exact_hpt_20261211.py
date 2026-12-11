"""Rebuild exact CMP-to-HPT internal route pointers from the accepted public snapshot."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory

TAR_SHA = '5ab00ae66d9b2e857d1524f3745a82c7769bf8ebe49b905ca933fe02e0b5da0c'
PIN = 'b03ec1736483eaea2c461ffabc594d0fa2b35d0b'
CMP = '0e5c00ba6b5ef1834cd41b12a02db2bb98a7be5a61bc5e1dabe0b53bf9b200e6'
HPT = '3f221b9685ce5181bda5a61d28c79ba982c3071004f82787543a74272510cee9'

def read_fixture(path):
    with path.open('rb') as f:
        assert file_digest(f,'sha256').hexdigest()==TAR_SHA
    with tarfile.open(path,'r:') as t:
        files={m.name.removeprefix('./'):m for m in t if m.isfile()}
        def raw(p):
            with t.extractfile(files[p]) as f:
                return f.read()
        mark=json.loads(raw('regulatory-delivery.json'))
        assert mark['source_commit']==PIN and mark['workflow_run']=='48865416757'
        hptmanifest=raw('web/cms-hpt-enforcement/manifest.json')
        hm=json.loads(hptmanifest); cm=json.loads(raw('web/cms-cmp-notice-index/manifest.json'))
        assert cm['source']['source_sha256']==CMP
        assert cm['source']['hpt_manifest_sha256']==sha256(hptmanifest).hexdigest()
        assert cm['source']['hpt_source_sha256']==hm['source']['source_sha256']==HPT
        raw_cmp=raw('web/cms-cmp-notice-index/shards/notices.json')
        assert sha256(raw_cmp).hexdigest()==cm['shards']['notices']['sha256']
        assert len(raw_cmp)==cm['shards']['notices']['bytes']
        aggregate={}; shards={}; seen=set()
        norm=lambda x:' '.join(x.split()).casefold()
        for state, pin in sorted(hm['shards'].items()):
            rr=raw('web/cms-hpt-enforcement/shards/'+state+'.json')
            assert len(rr)==pin['bytes'] and sha256(rr).hexdigest()==pin['sha256']
            j=json.loads(rr)
            assert j['source_sha256']==HPT and j['state']==state and len(j['rows'])==pin['rows']
            shards[state]=j['rows']
            for r in shards[state]:
                assert r[0] not in seen and r[6].strip().upper()==state
                seen.add(r[0])
                if r[9]=='CMP Notice' and r[11] in ('both_same','mdy_only'):
                    aggregate.setdefault((norm(r[3]),r[10]),[]).append((state,r))
        assert len(seen)==13355
        rows=json.loads(raw_cmp)['rows']; pointers={}; refs=[]
        for ix,(ordinal,label,effective,marker,entries) in enumerate(rows,1):
            assert ix==ordinal
            for index,(day,status,ids,candidate) in enumerate(entries,1):
                matches=aggregate.get((norm(label),day),[])
                assert [r[0] for st,r in matches]==ids and len(ids)<=1
                if matches:
                    st,r=matches[0]
                    assert r[10]==day and r[0] not in pointers
                    pointers[r[0]]=[st,r[2],day]
                    assert (r[13][0] if len(r[13])==1 else None)==candidate
                else:
                    assert candidate is None
                refs.append(dict(ordinal=ordinal,label=label,effective=effective,review=marker,
                                 reference=index,day=day,state=status,actions=ids,candidate=candidate))
        assert len(refs)==29 and len(pointers)==17
        return (dict(pointers=pointers,refs=refs,shards=shards,cmp=cm,hpt=HPT,
                     jurisdictions=json.loads(raw('web/public-directory/manifest.json'))['jurisdictions']),
                raw('product/product.js'))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('tar', type=Path)
    p.add_argument('candidate', type=Path, nargs='?')
    args=p.parse_args()
    fixture, baseline=read_fixture(args.tar)
    if args.candidate is None:
        print(json.dumps(fixture['pointers'], sort_keys=True, separators=(',',':')))
        return
    with TemporaryDirectory() as directory:
        root=Path(directory)
        (root/'rows.json').write_text(json.dumps(fixture))
        (root/'baseline.js').write_bytes(baseline)
        subprocess.run(['node',Path(__file__).with_name('test_cmp_notice_exact_hpt_20261211.mjs'),
                        root/'baseline.js',args.candidate,root/'rows.json'],check=True)

if __name__=='__main__':
    main()
