import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import {createHash} from 'node:crypto';
const [baseline,candidate,root]=process.argv.slice(2);
assert(baseline&&candidate&&root,'BASELINE_JS CANDIDATE_JS PUBLIC_REPO_ROOT required');
const read=p=>fs.readFileSync(path.join(root,'web',p));
const sha=x=>createHash('sha256').update(x).digest('hex');
const cap=read('hcris-capacity/hospital.json');
assert.equal(sha(cap),'48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5');
const man=JSON.parse(read('cms-qcor-hospital/manifest.json'));
const records=new Map();
for(const bucket of Object.keys(man.shards).sort()){
 const raw=read('cms-qcor-hospital/shards/'+bucket+'.json');
 assert.equal(sha(raw),man.shards[bucket].sha256);
 for(const [id,record] of Object.entries(JSON.parse(raw).records)){
  const key=bucket.split('-')[0]+':'+id;assert(!records.has(key));records.set(key,record);
 }
}
let reportCount=0, linked=0,noJoin=0;const unavailable={absent_provider_in_retained_qcor:0,ambiguous_directory_source:0,no_in_period_rows:0};const jurisdictions=new Set(),linkedReports=new Set();const base='https://jeremyhennessy.github.io/FacilitySignal/product/';
function load(src,record,location){
 const b={location:{href:location},URL,URLSearchParams,n:String,serial:1,app:{append(){}},historicalPins:{hospital:{payload:sha(cap)}},
  hospitalQcorSource:man.source.source_sha256,hospitalQcor:async()=>({record,manifest:man}),nursingRegulatoryBucket(){return '';},
  need(x){assert(x);},fiscalDate:s=>typeof s==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(s),
  hospitalReportedSurveyGroups:()=>({groups:[],ungrouped:0}),node:()=>({dataset:{},setAttribute(){},append(){},replaceChildren(){}}),
  add:a=>a,link:(_,href)=>{if(href.startsWith('#hospital-finding'))article.push(href);},controls(){},facts(){},
  namedTable(){},button:(label,fn)=>{if(label==='Export survey rows for this period CSV')fn();}, csv:(_,matrix)=>{b.exported=matrix;}};
 const article=[];
 const lines=src.split('\n');
 const route=lines.find(x=>x.startsWith('function route(view,p='));
 const labels=lines.find(x=>x.startsWith('const hospitalQcorLabels='));
 assert(route&&labels);
 const section=src.slice(src.indexOf('function periodSurveyRows('),src.indexOf('function hospitalCoordinate('));
 assert(section.length>3000);
 const attach=vm.runInNewContext(route+'\n'+labels+'\n'+section+'\nappendHospitalPeriodSurveys',b);
 return {attach,result:()=>JSON.stringify(b.exported??[]),article};
}
const old=fs.readFileSync(baseline,'utf8'),fresh=fs.readFileSync(candidate,'utf8');
for(const x of JSON.parse(cap).records){
 const r={ccn:x.ccn,state:x.state},record=records.get(x.state+':'+x.ccn);
 const back='#historical-reports?'+new URLSearchParams({source:'hospital',state:r.state,ccn:r.ccn,period:x.period_begin+'/'+x.period_end});
 const expected=record?.directory_sources.join()==='hospital'?record.rows.filter(a=>a[2]>=x.period_begin&&a[2]<=x.period_end):[];
 const full=base+'?utm_source=qualification&preview=1#historical-report';
 const a=load(old,record,full),b=load(fresh,record,full),c=load(fresh,record,base+'#historical-report');
 for(const p of [a,b,c])await p.attach(r,x,{aborted:false},1,back);
 assert.equal(a.article.length,expected.length);assert.deepEqual(a.article,b.article);assert.deepEqual(b.article,c.article);
 assert.equal(b.result(),c.result());const A=JSON.parse(a.result()),B=JSON.parse(b.result());
 if(!expected.length){assert.deepEqual(B,[]);noJoin++;unavailable[!record?'absent_provider_in_retained_qcor':record.directory_sources.join()!=='hospital'?'ambiguous_directory_source':'no_in_period_rows']++;continue;}
 reportCount++;jurisdictions.add(r.state);linkedReports.add(x.report_key);assert.equal(A.length,B.length);assert.equal(B.length-1,expected.length);assert.deepEqual(A[0],B[0]);
 let j=B[0].indexOf('facilitysignal_url');assert(j>=0);
 for(let i=1;i<B.length;i++){
  const u=new URL(A[i][j]),v=new URL(B[i][j]);
  assert.equal(u.search,'?utm_source=qualification&preview=1');u.search='';
  assert.equal(v.href,u.href);const [route,q]=v.hash.split('?');
  assert.equal(route,'#hospital-finding');
  assert.deepEqual(Object.fromEntries(new URLSearchParams(q)),{state:r.state,ccn:r.ccn,ordinal:String(expected[i-1][0]),fiscal_report:x.report_key});
  assert.deepEqual(B[i].slice(9,19),expected[i-1]);A[i][j]=v.href;assert.deepEqual(A[i],B[i]);linked++;
 }
}
assert.equal(linkedReports.size,reportCount);assert.equal(reportCount+noJoin,3561);
console.log(JSON.stringify({public_shards:Object.keys(man.shards).length,all_reports:reportCount+noJoin,matched_reports:reportCount,excluded_scope_cases:unavailable,jurisdictions:jurisdictions.size,exact_csv_rows:linked,untouched_source_cells:true,plain_tagged_equal:true,same_in_app_links:true}));
