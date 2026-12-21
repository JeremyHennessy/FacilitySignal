
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="e7a84fead176da759e9cbfa3be517c0800456089",pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"4df48f87e8938dbce1e56ab3dbe90556508976dc","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"dc8e5bedb813c943343a25a651a4994b23223812"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
(async()=>{
 const liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200,p);assert.equal(l.status,200,p);assert.equal(git(a.body),v,p);liveAssets[p]=git(l.body);if(p.endsWith('.js'))new(require('node:vm').Script)(a.body.toString())}
 const ht=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(ht.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));
 const pinsPublic={hospital:['hospital','48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5','222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a','CMS-2552-10'],
 nursing:['snf','fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f','36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce','CMS-2540-10']},fixture=[],sourceData={};
 const id=x=>x.state+':'+x.ccn;
 for(const [source,[segment,hash,dirHash,form]] of Object.entries(pinsPublic)){
  const [d,p]=await Promise.all([get('web/public-directory/'+source+'.json',dirHash),get('web/hcris-capacity/'+segment+'.json',hash)]),by=new Map();
  for(const row of p.records){const k=id(row);if(!by.has(k))by.set(k,[]);by.get(k).push(row)}
  const assess=r=>{const records=(by.get(id(r))||[]).slice().sort((a,b)=>b.period_begin.localeCompare(a.period_begin)||b.period_end.localeCompare(a.period_end)||a.report_key.localeCompare(b.report_key));return records.some((x,i)=>i&&records[i-1].period_begin<=x.period_end)?'ambiguous_periods':records.length?records:'not_in_cohort'};
  assert.equal(p.records.length,source==='hospital'?3561:13408);
  const multi=source==='hospital'?d.records.find(r=>assess(r).length>1&&Array.isArray(assess(r))):d.records.find(r=>Array.isArray(assess(r))&&assess(r).length===1);
  const none=d.records.find(r=>assess(r)==='not_in_cohort'),ambiguity=d.records.find(r=>assess(r)==='ambiguous_periods');assert(multi&&none);
  const f=r=>({source,state:r.state,ccn:r.ccn,name:r.name,release:d.release});fixture.push({s:f(multi),rows:assess(multi)},{s:f(none),rows:assess(none)});
  if(ambiguity)fixture.push({s:f(ambiguity),rows:assess(ambiguity)});
  if(source==='nursing'){assert(!d.records.some(r=>r.state===none.state&&r.ccn==='000000'));fixture.push({s:f({state:none.state,ccn:'000000',name:'Unmatched fixture'}),rows:'directory_unmatched'});}
  sourceData[source]={hash,dirHash,form,release:d.release,size:p.records.length};
 }
 const seed=fixture.map(x=>x.s),widths=[],controls=[],start=base+'product/?utm_source=qa#portfolio-evidence?fiscal=1',box=p=>p.locator('#portfolio-fiscal-reports[data-ready=true]');
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 async function open(w,fail='',suffix=''){
  const ctx=await browser.newContext({viewport:{width:w,height:900},serviceWorkers:'block',acceptDownloads:true}),errors=[];
  await ctx.addInitScript(a=>localStorage.setItem('facilitysignal.public.portfolio.v1',JSON.stringify(a)),seed);
  await ctx.route('**/*',async r=>{try{const u=new URL(r.request().url()),p=u.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(u.origin!=='http://localhost:8120')return await r.abort();
   if(p===fail)return r.fulfill({status:503,body:'controlled source failure'});
   const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+u.search):{status:404,body:Buffer.from('')};await r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
  }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}});
  const p=await ctx.newPage();p.setDefaultTimeout(45000);p.on('pageerror',e=>errors.push(e.message));await p.goto(start+suffix);await box(p).waitFor();return {ctx,p,errors};
 }
 async function result(p){
  const evt=p.waitForEvent('download');await box(p).getByRole('button',{name:'Export report coverage review (CSV)'}).click();const d=await evt,bb=[];for await(const b of await d.createReadStream())bb.push(b);
  const [header,...rows]=parse(Buffer.concat(bb).toString('utf8'));assert.equal(header.length,15);
  assert.equal(header[7],'fiscal_coverage_status');assert.equal(header[14],'exact_historical_report_url');return rows;
 }
 function expect(mode='all',fail=''){
  const rows=fixture.flatMap(({s,rows})=>{
   const code=fail==='dir'&&s.source==='nursing'?'directory_unavailable':fail==='reports'&&s.source==='nursing'&&rows!=='directory_unmatched'?'report_unavailable':rows;
   if(Array.isArray(code))return code.map(r=>[s.source,s.state,s.ccn,'verified_historical_report',r.report_key,r.period_begin,r.period_end,sourceData[s.source].hash]);
   return [[s.source,s.state,s.ccn,code,'','','','']]
  });
  return rows.filter(x=>mode==='all'||(mode==='verified')===(x[3]==='verified_historical_report'));
 }
 async function check(p,mode='all',fail=''){
  const rows=await result(p);assert.deepEqual(rows.map(x=>[...x.slice(0,3),x[7],...x.slice(10,14)]),expect(mode,fail));
  for(const r of rows){
   assert.equal(r[9],sourceData[r[0]].form);
   if(r[7]==='verified_historical_report'){
    const u=new URL(r[14]);assert(!u.search&&u.hash.startsWith('#historical-report?'));assert.equal(new URLSearchParams(u.hash.split('?')[1]).get('report'),r[10]);
   }else assert.equal(r[14],'');
  }
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 }
 try{
 for(const w of [360,390,640,768,1024,1440,1920]){
  const {ctx,p,errors}=await open(w);await check(p);
  await box(p).locator('select[name=fiscal_coverage]').selectOption('followup');await box(p).getByRole('button',{name:'Apply report coverage filter'}).click();await p.waitForURL(u=>u.hash.includes('fiscal_coverage=followup'));
  await box(p).getByText(expect('followup').length+' review rows shown',{exact:false}).waitFor();await check(p,'followup');
  assert.equal(await box(p).locator('#portfolio-fiscal-report-rows a[aria-label^="Open report "]').count(),0);
  if([390,1440].includes(w)){await p.goBack();await box(p).getByText(expect().length+' review rows shown',{exact:false}).waitFor();await check(p);}
  assert.deepEqual(errors,[]);widths.push(w);await ctx.close();
 }
 for(const [fail,path] of [['reports','web/hcris-capacity/snf.json'],['dir','web/public-directory/nursing.json']]){
  const {ctx,p,errors}=await open(390,path);await check(p,'all',fail);assert.deepEqual(errors,[]);await ctx.close();controls.push(fail+'-503-retained-as-unknown');
 }
 const invalid=await open(390,'','&fiscal_coverage=invalid');assert(!await box(invalid.p).getByRole('button',{name:'Export report coverage review (CSV)'}).isEnabled());await invalid.ctx.close();controls.push('unknown-filter-no-export');
 console.log('RESULT '+JSON.stringify({runtime:ref,liveAssets,widths,controls,expected:expect().map(x=>x.slice(0,5)),sources:sourceData}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
