// Input: JSON {versions, forks, patches}, canonical LF GitHub text fetched at
// the pinned base and three ordered heads in the accompanying receipt.
// patches entries are arrays of {filename,patch} objects (no structured wrappers).
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
const input=JSON.parse(readFileSync(0,'utf8'));
const assert=(v,m)=>{if(!v)throw new Error(m);};
const hash=s=>createHash('sha256').update(s).digest('hex');
function apply(s,p) {
  let start=0;
  for(const h of p.split(/^@@ .* @@.*\n/m).slice(1)){
    const lines=h.split('\n');
    const fragment=sign=>lines.filter(l=>l[0]===' '||l[0]===sign).map(l=>l.slice(1)).join('\n');
    const from=fragment('-'), to=fragment('+');
    if(!from){assert(!s,'add over an existing file');s=to+'\n';continue;}
    const i=s.indexOf(from,start);
    assert(i>=0&&s.indexOf(from,i+from.length)<0,'missing or ambiguous patch context');
    s=s.slice(0,i)+to+s.slice(i+from.length);start=i+to.length;
  }
  return s;
}
assert(input.patches?.length===3&&input.forks?.length===3,'three exact heads required');
let tested=0;
for(const [i,group] of input.patches.entries())for(const {filename,patch} of group){
  assert(/^@@ /m.test(patch),'missing patch hunk');
  assert(apply(input.versions[filename]??'',patch)===input.forks[i][filename],'standalone parity: '+filename);
  tested++;
}
assert(tested===17,'changed path count');
let baseline;
for(const order of [[0,1,2],[0,2,1],[1,0,2],[1,2,0],[2,0,1],[2,1,0]]){
  const out={...input.versions};
  for(const i of order)for(const {filename,patch} of input.patches[i]){
    if(filename!=='product/index.html')out[filename]=apply(out[filename]??'',patch);
  }
  // The common authored HTML differs only at its generated JavaScript stamp.
  const needle=/"product\.js\?v=[0-9a-f]{16}"/g;
  assert([...out['product/index.html'].matchAll(needle)].length===1,'asset reference must be unique');
  out['product/index.html']=out['product/index.html'].replace(needle,'"product.js?v='+hash(out['product/product.js']).slice(0,16)+'"');
  assert(!baseline||Object.keys(out).every(p=>out[p]===baseline[p]),'order-dependent output');
  baseline=out;
}
const result={paths:tested,orders:6,js:hash(baseline['product/product.js']),html:hash(baseline['product/index.html']),tests:hash(baseline['scripts/test_greenfield_product.py'])};
assert(result.js==='20eaf09e62d04efa08f6ac48c5e95f0ddab4b9375282c694a1819f6f80910823'&&result.html==='41d9f18fbc6a9e7b82a8ef081c6efd348d6bca6daa84cac28c939de802f9e81b'&&result.tests==='93ddece04710a84d9fb3525178df8845a4103e5cdce9966e5d82eb27a249c9a1','unexpected exact byte output');
console.log(JSON.stringify(result));
