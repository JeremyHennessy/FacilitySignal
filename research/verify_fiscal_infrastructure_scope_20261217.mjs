import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
const root=process.argv[2], rawJs=process.argv.slice(3,6).map(p=>readFileSync(p));
const gitBlob=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
assert.deepEqual(rawJs.map(gitBlob),["f23dd54feebc92bf97a5baa043658ab0dfea8c3f","045db42d4c9d86608c173d8bd0edc58784c44930","e1cff852978214ac513754ac836ff49e6aa66492"]);
const keys=["function fiscalDate(","function nursingCorrectionMatches(","function nursingCitationDateSeverityMatches(","const nursingCitationFamilies=","const nursingRegulatoryPin=","const systemTopics=","function systemMatches(","function nursingPeriodRows(","const periodLimits=","async function appendReportFindings("];
const oneLine=new Set([keys[0],keys[1],keys[3],keys[4],keys[8]]);
function excerpt(s,k){
 const i=s.indexOf(k);assert.ok(i>=0,k);
 const j=oneLine.has(k)?s.indexOf('\n',i):s.indexOf('\n}',i)+2+(k===keys[5]?1:0);
 assert.ok(j>i,k);return s.slice(i,j);
}
const src=rawJs.map(b=>keys.map(k=>excerpt(b.toString('utf8'),k)).join('\n'));
const sourceDir=join(root,'web/cms-nursing-regulatory');
const hash=b=>createHash('sha256').update(b).digest('hex');
function raw(p){return readFileSync(p);}
function parse(p){return JSON.parse(raw(p));}
function engine(code){
const env={
 loadNursingRegulatory:async ()=>({records:env.records}),
 panel:(heading,...children)=>({heading,children,append(...x){this.children.push(...x)}}),
 node:(t,c,body)=>({body}), namedTable:(id,label,cols,rows)=>({id,label,cols,rows}),
 nursingPeriodPanel:(records,r,x)=>({all:env.rows(records,x).map(v=>[v.family,v.position,v.row[0],v.row[2]])}),
 originalCitationView:(r,records,signal,o)=>({recordIdentity:[r.state,r.ccn,o.report.report_key]}),
 link:(title,url)=>({title,url}),route:(name,f)=>({name,f}),n:String,
 app:{append(...out){env.output=out;}},serial:3,
 need:(test,msg)=>assert.ok(test,msg),
};
const z=new Function('env','const {loadNursingRegulatory,panel,node,namedTable,nursingPeriodPanel,originalCitationView,link,route,n,app,serial,need}=env;\n'+code+'\nreturn { topics:systemTopics, pin:nursingRegulatoryPin, serve:appendReportFindings, rows:nursingPeriodRows }')(env);
env.rows=z.rows;
return {topics:z.topics,pin:z.pin,run:async(records,r,s)=>{env.records=records;env.output=null;await z.serve(r,r,s,3,null);return env.output}};
}
const [baseline,broken,candidate]=src.map(engine);
const actual=raw(join(sourceDir,'manifest.json'));assert.equal(hash(actual),candidate.pin);
const manifest=JSON.parse(actual), records=new Map(); const count={health_citations:0,fire_citations:0};
for(const [bucket,pin] of Object.entries(manifest.shards)){
 const b=raw(join(sourceDir,'shards',bucket+'.json'));
 assert.equal(b.length,pin.bytes);assert.equal(hash(b),pin.sha256);
 const j=JSON.parse(b);assert.equal(j.bucket,bucket);assert.equal(j.release,manifest.release);
 for(const [ccn,row] of Object.entries(j.records)){
  const key=bucket.split('-')[0]+':'+ccn;assert.ok(!records.has(key));records.set(key,row);
  for(const fam of Object.keys(count))count[fam]+=row[fam].length;
 }
}
assert.deepEqual(count,{health_citations:418682,fire_citations:200387});
const reports=parse(join(root,'web/cms-snf-fy2024/contract-personnel.json')).records, ids=new Set();
const {infection_control,...infra}=candidate.topics;
assert.deepEqual(infection_control[1],['F0880']);assert.deepEqual(infra,baseline.topics);
const absent={health_citations:[],fire_citations:[]};
let joined=0,miss=0,hardwareRows=0,periodsWithInfra=0,periodsWithF=0,fRows=0,both=0,empty=0,control=0,abort=0;let positive;
for(const x of reports){
 assert.ok(!ids.has(x.report_key));ids.add(x.report_key);
 const k=x.state+':'+x.ccn,row=records.get(k);if(!row){miss++;continue;}
 joined++;
 const a=await baseline.run(row,x,{aborted:false}),b=await candidate.run(row,x,{aborted:false});
 assert.deepEqual(JSON.parse(JSON.stringify(a)),JSON.parse(JSON.stringify(b)));
 assert.equal(b[0].heading,'Infrastructure findings during this fiscal period');
 assert.deepEqual(b[2].recordIdentity,[x.state,x.ccn,x.report_key]);
 const table=b[0].children.find(o=>o.id==='period-finding-topics');
 if(table){assert.equal(table.label,'Infrastructure findings in this report period');periodsWithInfra++;}
 const local=[];
 for(const fam of ['health_citations','fire_citations'])for(let i=0;i<row[fam].length;i++){
  const r=row[fam][i];if(r[0]>=x.period_begin&&r[0]<=x.period_end)local.push([fam,i+1,r[0],r[2]]);
 }
 const key=r=>r.join('|');assert.deepEqual(b[1].all.map(key).sort(),local.map(key).sort());
 if(local.length===0)empty++;
 const matches=local.filter(r=>r[3]==='F0880'); if(matches.length){periodsWithF++;fRows+=matches.length;if(table)both++;if(!positive)positive=x;}
 for(const [topic,[label,codes]] of Object.entries(infra)){
  const exact=local.filter(r=>codes.includes(r[3]));
  const observed=table?.rows.filter(r=>r[0].url.f.topic===topic)??[];
  assert.equal(observed.length,exact.length?1:0);
  if(exact.length){
   const [link,n,date,tags]=observed[0];
   assert.deepEqual(link,{title:label,url:{name:'commercial',f:{context:'nursing-systems',state:x.state,q:x.ccn,topic,from:x.period_begin,to:x.period_end}}});
   assert.equal(n,String(exact.length));assert.equal(date,exact.map(r=>r[2]).sort().at(-1));
   assert.equal(tags,[...new Set(exact.map(r=>r[3]))].sort().join(', '));hardwareRows+=exact.length;
  }
 }
 if(x.report_key==='1421179'){assert.equal(x.state,'AZ');assert.equal(x.contract_labor_usd,876112);assert.ok(table.rows.some(r=>r[3].includes('K0521')));control++;}
}
assert.equal(control,1);assert.equal(await candidate.run(absent,reports[0],{aborted:true}),null);abort++;
const negative=await broken.run(records.get(positive.state+':'+positive.ccn),positive,{aborted:false});
assert.notEqual(negative[0].heading,'Infrastructure findings during this fiscal period');
assert.ok(negative[0].children.find(o=>o.id==='period-finding-topics').rows.some(r=>r[3]==='F0880'));
console.log(JSON.stringify({shards:Object.keys(manifest.shards).length,count,reportCount:reports.length,joined,miss,hardwareRows,periodsWithInfra,periodsWithF,fRows,both,empty,control,abort,negativeReport:positive.report_key,publicProjectionSha:hash(raw(join(root,'web/cms-snf-fy2024/contract-personnel.json')))},null,2));
