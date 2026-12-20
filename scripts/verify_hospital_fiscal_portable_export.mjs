import fs from 'node:fs';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
const [beforePath,afterPath,matrixPath,narrowPath]=process.argv.slice(2);
const plain='https://jeremyhennessy.github.io/FacilitySignal/product/';
const tagged=plain+'?utm_source=chatgpt#historical-reports?source=hospital&finance=maintenance';
function read(file,hash){
 const buf=fs.readFileSync(file);assert.equal(createHash('sha256').update(buf).digest('hex'),hash);
 const input=buf.toString(), rows=[];let pos=0,row=[];
 for(const m of input.matchAll(/"((?:[^"]|"")*)"([,]|\r?\n|$)/gy)){
  assert.equal(m.index,pos);pos=m.index+m[0].length;row.push(m[1].replaceAll('""','"'));
  if(m[2]!==','){rows.push(row);row=[]}
 }
 assert.equal(pos,input.length);assert.equal(row.length,0);return rows;
}
const [header,...rows]=read(matrixPath,'de895ad90c65330a4dd5350c7520b7811792e2e652fdf990eab2096021d14ffb');
const [nhead,...narrow]=read(narrowPath,'b6eff9c2cd15c2f2cc4f5c16467864016a34b53da219bc3c712a3f0a92daf951');
assert.equal(rows.length,3561);assert.equal(narrow.length,rows.length);
assert.equal(header.length,48);assert.equal(nhead.length,16);assert.equal(nhead[8],'value_usd');
assert.equal(header[6],'maintenance_usd');assert.equal(header[44],'report_url');
const data=new Map(), items=[], states={missing:0,negative:0,zero:0,positive:0};
for(const [i,r] of rows.entries()){
 assert.equal(r.length,48);assert.deepEqual(narrow[i].slice(0,6),r.slice(0,6));assert.equal(narrow[i][8],r[6]);
 const [ccn,state,name,report_key,period_begin,period_end]=r;
 assert.match(ccn,/^[0-9A-Z]{6}$/);assert.match(state,/^[A-Z]{2}$/);
 assert(!data.has(report_key));
 const x={ccn,state,report_key,period_begin,period_end};
 const vals=r.slice(6,44).map(v=>{
   if(v===''){states.missing++;return null}
   assert.match(v,/^-?\d+$/);const n=Number(v);assert(Number.isSafeInteger(n));
   states[n<0?'negative':n===0?'zero':'positive']++;return n
 });
 data.set(report_key,{x,amounts:vals.slice(0,16),details:vals.slice(16)});
 items.push({provider:{source:'hospital',ccn,state,name},report:x});
}
function bind(file,loc){
 const s=fs.readFileSync(file,'utf8');new Function(s);
 const a=(start,end)=>{const i=s.indexOf(start);assert(i>=0);const j=s.indexOf(end,i+start.length);assert(j>i);return s.slice(i,j)};
 const lines=['const hospitalFiscalPin=','const hospitalDetailPin=','const fiscalMeasures=','function route(view'].map(k=>a(k,'\n'));
 const lists=['const hospitalAmounts=','const hospitalDetailMeasures='].map(k=>a(k,'\n];')+'\n];');
 const fn=a('function hospitalAmountsFor(','function hospitalFinancialCSV(');
 return new Function('location','URL','URLSearchParams','need',[...lists,...lines,fn,'return hospitalFiscalMatrix;'].join('\n'))(new URL(loc),URL,URLSearchParams,(v,m)=>assert(v,m));
}
const live=bind(beforePath,tagged)(items,data);
assert.deepEqual(live[0],header);
const after=bind(afterPath,tagged), locations=[after,bind(afterPath,plain+'#historical-reports'),bind(afterPath,plain+'?utm_source=synthetic&review_fixture=1#historical-reports')];
const results=locations.map(f=>f(items,data));
for(const list of results)assert.deepEqual(list[0],header);
const write=v=>{const s=String(v??'');return typeof v!=='number'&&/^[\s]*[=+@-]/.test(s)?"'"+s:s};
let leading=0;
for(const [i,r] of rows.entries()){
 assert.deepEqual(live[i+1].map(write),r);
 const url=new URL(r[44]);assert.equal(url.search,'?utm_source=chatgpt');url.search='';
 const expected=r.slice();expected[44]=url.href;
 assert.equal(url.origin+url.pathname,plain);
 const [path,qs]=url.hash.split('?');assert.equal(path,'#historical-report');
 assert.deepEqual(Object.fromEntries(new URLSearchParams(qs)),{source:'hospital',state:r[1],ccn:r[0],report:r[3]});
 if(r[0].startsWith('0'))leading++;
 for(const list of results)assert.deepEqual(list[i+1].map(write),expected);
}
const good=items[0];
assert.throws(()=>after([good,good],data),/Incomplete or duplicate fiscal report/);
for(const bad of [{...good,provider:{...good.provider,source:'nursing'}},{...good,provider:{...good.provider,state:'ZZ'}},{...good,report:{...good.report,period_end:'2999-01-01'}}]) assert.throws(()=>after([bad],data),/Fiscal report mismatch/);
const faulty=new Map(data);faulty.set(good.report.report_key,{...data.get(good.report.report_key),details:[]});
assert.throws(()=>after([good],faulty),/Incomplete or duplicate fiscal report/);
console.log(JSON.stringify({reports:rows.length,fields:header.length,untouchedCells:rows.length*(header.length-1),leading,states,wrong:5,narrowExact:rows.length}));
