
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="4ae4ce7908ae7867e21312ee2a9386ea181f0139", pins={"product/client.css":"0d85e4ec199f749c4808d227f067e6e3fa14d74e","product/index.html":"161690c442f6ea790d6810d540f2e4d09796aeb1","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"f5b3afa6e3c50b2f8daa4f440e3336f8f7436b35"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
const cms={
 hospital:['hospital','48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5','222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a'],
 nursing:['snf','fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f','36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce'],
 dialysis:['','','e8343f678ec1780ac49047f162754657f60eaa3f61b1d4f48ea4b55d39d4008a']
};
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
(async()=>{
 const liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p), l=await file(live+p);assert.equal(a.status,200,p);assert.equal(l.status,200,p);assert.equal(git(a.body),v,p);liveAssets[p]=git(l.body);if(p.endsWith('.js'))new (require('node:vm').Script)(a.body.toString());}
 const ht=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(ht.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));
 const fixtures=[],expected=[];for(const [type,[form,h,d]] of Object.entries(cms)){
  const directory=await get('web/public-directory/'+type+'.json',d);
  const pick=(r)=>({source:type,state:r.state,ccn:r.ccn,name:r.name,release:directory.release});
  if(!form){fixtures.push(pick(directory.records.find(r=>r.state==='AZ')));continue}
  const pack=await get('web/hcris-capacity/'+form+'.json',h),id=type==='hospital'?'031309':'035070';
  const r=directory.records.find(r=>r.ccn===id&&r.state==='AZ'),rows=pack.records.filter(x=>x.ccn===id&&x.state==='AZ');assert(r&&rows.length);
  fixtures.push(pick(r));expected.push(...rows.map(x=>({...x,source:type,hash:h})));
  if(type==='hospital'){const linked=new Set(pack.records.map(r=>r.state+':'+r.ccn));const missing=directory.records.find(r=>r.state==='AZ'&&!linked.has(r.state+':'+r.ccn));assert(missing);fixtures.push(pick(missing));}
 }
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 const out={runtime:ref,liveAssets,verified:expected.map(x=>[x.source,x.ccn,x.report_key,x.period_begin,x.period_end]),widths:[],controls:[]};
 async function open(width,fail=null,f=fixtures){
  const c=await browser.newContext({viewport:{width,height:920},acceptDownloads:true,serviceWorkers:'block'}),errors=[],requested=[];
  await c.addInitScript(fs=>{if(!localStorage.getItem('facilitysignal.public.portfolio.v1'))localStorage.setItem('facilitysignal.public.portfolio.v1',JSON.stringify(fs))},f);
  await c.route('**/*',async r=>{try{const u=new URL(r.request().url()),p=u.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(u.origin!=='http://localhost:8120')return r.abort();
    if(p.startsWith('web/hcris-capacity/'))requested.push(p);
    if(p===fail)return r.fulfill({status:503,body:'temporary test outage'});
    const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+u.search):{status:404,body:Buffer.from('')};
    return r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
   }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}});
  const p=await c.newPage();p.setDefaultTimeout(45000);p.on('pageerror',e=>errors.push(e.message));return {c,p,errors,requested};
 }
 const scope=base+'product/?utm_source=isolatedqa#portfolio-evidence?state=AZ&portfolio_state=AZ';
 const sec=p=>p.locator('#portfolio-fiscal-reports[data-ready=true]');
 const getCsv=async p=>{const pending=p.waitForEvent('download');await p.getByRole('button',{name:'Export verified historical report links',exact:true}).click();const d=await pending,a=[];for await(const z of await d.createReadStream())a.push(z);const [h,...rows]=parse(Buffer.concat(a).toString().replace(/^\uFEFF/,''));return rows.map(r=>Object.fromEntries(h.map((x,i)=>[x,r[i]])))};
 try{
 for(const width of [390,768,1024,1440,1920,2560,3440]){
  const t=await open(width);try{const p=t.p;await p.goto(scope);const start=p.getByRole('link',{name:'Check saved providers for historical reports',exact:true});await start.waitFor();assert.deepEqual(t.requested,[]);await start.click();await sec(p).waitFor();
   const table=p.getByRole('region',{name:'Historical cost-report evidence by saved provider'});assert.equal(await table.getByText('No exact report in this cohort',{exact:true}).count(),1);assert.equal(await table.getByText('Verified historical report',{exact:true}).count(),expected.length);assert(!(await table.innerText()).includes(fixtures.find(r=>r.source==='dialysis').name));
   const csv=await getCsv(p);assert.equal(csv.length,expected.length);for(const r of csv){
    const x=expected.find(x=>x.source===r.provider_category&&x.report_key===r.report_key);assert(x);assert.deepEqual([r.reported_jurisdiction,r.provider_ccn,r.fiscal_period_begin,r.fiscal_period_end,r.report_projection_sha256],[x.state,x.ccn,x.period_begin,x.period_end,x.hash]);
    const link=new URL(r.exact_historical_report_url);assert.equal(link.search,'');assert.equal(new URLSearchParams(link.hash.split('?')[1]).get('return'),null);
   }
   assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));const first=table.getByRole('link',{name:/Open report/}).first();
   await first.click();await p.getByRole('heading',{name:/Historical cost report/}).waitFor();await p.getByRole('link',{name:'Back to historical research',exact:true}).click();await sec(p).waitFor();assert(new URL(p.url()).hash.includes('state=AZ'));assert(new URL(p.url()).hash.includes('fiscal=1'));
   if(width===390){const fresh=await open(width,null,[]);try{await fresh.p.goto(csv[0].exact_historical_report_url);await fresh.p.getByRole('heading',{name:'Historical cost report '+csv[0].report_key,exact:true}).waitFor();out.controls.push('fresh-CSV-link');}finally{await fresh.c.close();}}
   assert.deepEqual(t.errors,[]);out.widths.push(width);
  }finally{await t.c.close();}
 }
 const t=await open(390,'web/hcris-capacity/hospital.json');
 try{await t.p.goto(scope+'&fiscal=1');await sec(t.p).waitFor();assert((await sec(t.p).innerText()).includes('Report source unavailable'));const csv=await getCsv(t.p);assert(csv.length&&csv.every(x=>x.provider_category==='nursing'));out.controls.push('hospital-outage-does-not-hide-nursing');}finally{await t.c.close();}
 }finally{await browser.close()}
 console.log(JSON.stringify(out));
})().catch(e=>{console.error(e.stack);process.exitCode=1});
