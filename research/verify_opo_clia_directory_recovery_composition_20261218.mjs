// Input JSON: {files: {"base:path": {s: text}, "771:path": {s: text}, ...}, patches: [PR patch wrappers], numbers: [771,772,773,774]}.
// Fetch the pinned base and prior candidate blobs as UTF-8 text; compare across exact patch orders.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createHash} from 'node:crypto';
function apply(text, patch, name) {
  const chunks=patch.split(/^@@[^\n]*@@[^\n]*\n/m).slice(1);
  assert.ok(chunks.length,name);
  for(const chunk of chunks){
    const lines=chunk.replace(/\n$/,'').split('\n');
    const old=lines.filter(l=>l[0]===' '||l[0]==='-').map(l=>l.slice(1)).join('\n');
    const upd=lines.filter(l=>l[0]===' '||l[0]==='+').map(l=>l.slice(1)).join('\n');
    if(!old){ assert.ok(!text,name); text=upd+'\n'; continue; }
    const padded='\n'+text, key='\n'+old+'\n', where=padded.indexOf(key);
    assert.ok(where>=0&&padded.indexOf(key,where+1)<0,name+' ambiguous or missing hunk');
    text=(padded.slice(0,where)+'\n'+upd+'\n'+padded.slice(where+key.length)).slice(1);
  }
  return text;
}
const hash=s=>createHash('sha256').update(s).digest('hex');
function run(data){
const {files,patches,numbers}=data;
let count=0;
for(let i=0;i<numbers.length;i++){
 for(const x of patches[i].patches){
   const p=x.filename,b=files['base:'+p]?.s??'';
   assert.equal(apply(b,x.patch,numbers[i]+':'+p),files[numbers[i]+':'+p]?.s,numbers[i]+':'+p);
   count++;
 }
}
const all=[];
const permutations=(a,prefix=[])=>a.length?a.forEach((x,i)=>permutations(a.filter((_,j)=>j!==i),[...prefix,x])):all.push(prefix);
permutations(numbers.map((_,i)=>i));
let reference, expectedTree;
for(const order of all){
 const tree={};
 for(const i of order)for(const x of patches[i].patches){
   const p=x.filename;if(p==='product/index.html')continue;
   tree[p]=apply(tree[p]??files['base:'+p]?.s??'',x.patch,numbers[i]+':'+p);
 }
 const html=files['base:product/index.html'].s.replace(/product\.js\?v=[\da-f]{16}/,'product.js?v='+hash(tree['product/product.js']).slice(0,16));
 tree['product/index.html']=html;
 const h=Object.fromEntries(Object.keys(tree).sort().map(p=>[p,hash(tree[p])]));
 if(expectedTree)assert.deepEqual(tree,expectedTree);else expectedTree=tree; reference=h;
}
assert.equal(count,21);
assert.equal(all.length,24);
assert.equal(reference['product/product.js'],'b76288d8c81082e0ccb964b627a44b6c18851266fae54136007e6560539ca728');
assert.equal(reference['product/index.html'],'dcf1b27c145e885f5f334e1880be5be3f61bda4eb0331c6e104cec704fa66a06');
assert.equal(reference['scripts/test_greenfield_product.py'],'4486fe6a2e5f2717a7b07fc52c660283334958a13c51383fb54f21d3553a5890');
return {count,composition_orders:all.length,hashes:reference};
}
if(process.argv[2])console.log(JSON.stringify(run(JSON.parse(fs.readFileSync(process.argv[2],'utf8'))),null,2));
