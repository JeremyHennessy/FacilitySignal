import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const app=readFileSync(process.argv[2]||'product/product.js','utf8').split('\n');
const patch=readFileSync(new URL('./snf-exact-report-return-20261220.patch',import.meta.url),'utf8').split('\n');
const h=patch.flatMap((line,i)=>line.startsWith('@@ ')?[[Number(line.match(/^@@ -(\d+)/)[1])+1,patch[i+2].slice(1),patch[i+3].slice(1)]]:[]);
assert.equal(h.length,3);
const changed=app.slice();
for(const [no,old,value] of h){assert.equal(app[no-1],old);changed[no-1]=value;}
const compile=lines=>new Function('panel','node','namedTable','snfFinancialRow','reportLink','n','provenance','historicalPins','button','pin',
  lines.slice(144,154).join('\n').replaceAll('snfFinancialPin','pin')+'\nreturn snfFinancialPanel');
const stub=()=>({append(...xs){this.result=xs;}});
const rows=[{report_key:'1450316',period_begin:'2024-07-01',period_end:'2025-06-30',contract_labor_usd:null},
{report_key:'00002',period_begin:'2024-07-01',period_end:'2025-06-30',contract_labor_usd:42}];
const make=fn=>fn(stub,()=>{},(...x)=>x,(_f,_r,x)=>x,(_r,x)=>({link:x.report_key}),String,()=>{}, {nursing:{official:'source'}},()=>{}, {limit:'limit'});
const old=make(compile(app))({},rows,{});
const list=make(compile(changed))({},rows,{});
const exact=make(compile(changed))({},rows,{},'1450316');
assert.deepEqual(list.result[0],old.result[0]);
assert.equal(old.result[0][3][0][0].link,'1450316');
assert.equal(exact.result[0][3][0][0],'1450316');
assert.deepEqual(exact.result[0][3][0].slice(1),old.result[0][3][0].slice(1));
assert.deepEqual(exact.result[0][3][1],old.result[0][3][1]);
assert(changed[1120].includes('snfFinancialPanel(r,[x],data,x.report_key)'));
assert(changed[6591].includes('snfFinancialPanel(r,results[0].value,results[1].value)'));
console.log('11 assertions including exact patch preimages, same-report refusal, and unaffected dossier links');
