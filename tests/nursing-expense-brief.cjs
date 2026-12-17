const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const js=fs.readFileSync(path.join(__dirname,'../product/product.js'),'utf8');
const cut=(a,b)=>js.slice(js.indexOf(a),js.indexOf(b,js.indexOf(a)+1));
const brief=Function('snfPublic','need',cut('function route(', '\n')+cut('function nursingBriefHref(', '\n')+cut('const nursingStatementPin=','function nursingStatementMap(')+cut('function nursingCostRow(','function nursingCostText(')+cut('function nursingExpenseBriefRows(','function nursingBriefRows(')+'return nursingExpenseBriefRows')(()=>true,assert.ok);
const sample={source:'nursing',state:'VA',ccn:'495096'};
const test={state:'VA',ccn:'495096',report_key:'1404701',period_begin:'2023-10-01',period_end:'2024-09-30'};
assert.deepEqual(brief(sample,[],null),[]);
const unavailable=brief(sample,[test],null)[0];
assert.equal(unavailable.state,'source_unavailable');
assert.equal(unavailable.source,'CMS-2540-10 · Cost statement');
assert.equal(unavailable.value,null);
assert.throws(()=>brief(sample,[test],new Map()),/exact nursing/);
if(process.argv[2]){
 const read=file=>JSON.parse(fs.readFileSync(path.join(process.argv[2],file)));
 const reports=read("hcris-capacity/snf.json").records;
 const pack=read("cms-snf-expenses/statement.json");
 const data=new Map(pack.records.map(([identity,values,mask])=>[identity[0],{identity,values,mask}]));
 let split=0,reported=0,missing=0;
 for(const x of reports){
  const rows=brief({source:'nursing',ccn:x.ccn,state:x.state},[x],data);
  assert.equal(rows.length,10);
  rows.forEach((r,i)=>{
   const {values,mask}=data.get(x.report_key);
   assert.equal(r.metric,pack.labels[i]);
   assert.equal(r.source,pack.form+' · '+pack.coordinates[i].join('/'));
   assert.equal(r.reference,x.report_key);
   const q=new URLSearchParams(r.href.split('?')[1]);
   assert.equal(q.get('report'),x.report_key);assert.equal(q.get('ccn'),x.ccn);assert.equal(q.get('state'),x.state);
   if(mask&(1<<i)){assert.equal(r.state,'split_category');assert.equal(r.value,null);split++}
   else if(values[i]===null){assert.equal(r.state,'not_reported');assert.equal(r.value,null);missing++}
   else{assert.equal(r.value,values[i]);assert.equal(r.state,values[i]===0?'reported_zero':'reported');reported++}
  });
 }
 assert.deepEqual([reports.length,reported,missing,split],[13408,128160,5865,55]);
 console.log('SNF',reports.length,reported,missing,split);
}
