"""Exercise the actual old/new link code over the complete admitted HPT edition."""
import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory

TAR = '5ab00ae66d9b2e857d1524f3745a82c7769bf8ebe49b905ca933fe02e0b5da0c'
RUNTIME = 'b03ec1736483eaea2c461ffabc594d0fa2b35d0b'
CANDIDATE_JS = '6d21029f8ef3ed5826b9dbf6a53b7a39cef4179f79f31a3856fee7af1c46337e'
CMS_EDITION = '3f221b9685ce5181bda5a61d28c79ba982c3071004f82787543a74272510cee9'


def require_pinned(condition, message):
    if not condition:
        raise SystemExit(message)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('sealed_tar', type=Path)
    p.add_argument('candidate_js', type=Path)
    args = p.parse_args()
    with args.sealed_tar.open('rb') as f:
        require_pinned(file_digest(f, 'sha256').hexdigest() == TAR,
                       'Sealed public runtime SHA-256 mismatch')
    require_pinned(sha256(args.candidate_js.read_bytes()).hexdigest() == CANDIDATE_JS,
                   'Exact price-transparency candidate JS SHA-256 mismatch')
    with tarfile.open(args.sealed_tar, 'r:') as t, TemporaryDirectory() as tmp:
        files = {m.name.removeprefix('./'): m for m in t if m.isfile()}
        def raw(p):
            with t.extractfile(files[p]) as f:
                return f.read()
        marker = json.loads(raw('regulatory-delivery.json'))
        require_pinned(marker['source_commit'] == RUNTIME and marker['workflow_run'] == '48865416757',
                       'Sealed public runtime provenance mismatch')
        prefix = 'web/cms-hpt-enforcement/'
        manifest = json.loads(raw(prefix+'manifest.json'))
        require_pinned(manifest['source']['source_sha256'] == CMS_EDITION,
                       'Price-transparency source edition mismatch')
        states = json.loads(raw('web/public-directory/manifest.json'))['jurisdictions']
        shards = {}
        for k, pin in manifest['shards'].items():
            content = raw(f'{prefix}shards/{k}.json')
            require_pinned(sha256(content).hexdigest() == pin['sha256'] and len(content) == pin['bytes'],
                           f'Price-transparency shard byte pin mismatch: {k}')
            s = json.loads(content)
            require_pinned(s['state'] == k and s['source_sha256'] == CMS_EDITION,
                           f'Price-transparency shard source identity mismatch: {k}')
            shards[k] = s['rows']
        loc = Path(tmp)
        (loc/'baseline.js').write_bytes(raw('product/product.js'))
        (loc/'cases.json').write_text(json.dumps(dict(manifest=manifest, jurisdictions=states, shards=shards)))
        js = Path(__file__).with_name('test_hpt_exact_action_national_20261211.mjs')
        subprocess.run(['node', js, loc/'baseline.js', args.candidate_js, loc/'cases.json'], check=True)

if __name__ == '__main__':
    main()
