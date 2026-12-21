
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="39ba8cc4853469579479c002192d740b220e13c0",pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"15034e3dc84494965c8b62cd039064417b225c37","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"782c18c13c21cd0f811a652635985aaee4e85b8f"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
(async()=>{
 const liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200,p);assert.equal(l.status,200,p);assert.equal(git(a.body),v,p);liveAssets[p]=git(l.body);if(p.endsWith('.js'))new(require('node:vm').Script)(a.body.toString())}
 const ht=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(ht.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));

 const dir=await get('web/public-directory/nursing.json','36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce');
 const fiscal=await get('web/hcris-capacity/snf.json','fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f');
 const wi='WI', group='nursing|2024-01-01|2024-12-31', idx=new Map(dir.records.filter(r=>r.state===wi).map(r=>[r.ccn,r]));
 const a=fiscal.records.filter(r=>r.state===wi&&r.period_begin==='2024-01-01'&&r.period_end==='2024-12-31'&&idx.has(r.ccn)&&fiscal.records.filter(x=>x.state===wi&&x.ccn===r.ccn).length===1).slice(0,5);assert.equal(a.length,5);
 const seed=a.map(r=>{const d=idx.get(r.ccn);return {source:'nursing',state:wi,ccn:r.ccn,release:dir.release,name:d.name}});
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 const selector='#portfolio-fiscal-pairs select',start=base+'product/?utm_source=qa#portfolio-evidence?fiscal=1&source=nursing&state=WI';
 async function open(width,opts={}){
  const ctx=await browser.newContext({viewport:{width,height:900},serviceWorkers:'block'}),errors=[];
  await ctx.addInitScript(({seed,opts})=>{
   if(localStorage.getItem('facilitysignal.public.portfolio.v1')===null)localStorage.setItem('facilitysignal.public.portfolio.v1',JSON.stringify(seed));
   if(opts.session)sessionStorage.setItem('facilitysignal.public.portfolio-fiscal-selection.v1',opts.session);
   if(opts.deny){const a=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(this===window.sessionStorage)throw Error('User disabled session writes');return a.call(this,k,v);}}
  },{seed,opts});
  await ctx.route('**/*',async r=>{try{const uri=new URL(r.request().url()),p=uri.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(uri.origin!=='http://localhost:8120')return await r.abort();
   if(opts.unavailable&&p==='web/hcris-capacity/snf.json')return r.fulfill({status:503,body:'controlled source failure'});
   const data=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+uri.search):{status:404,body:Buffer.from('')};
   return await r.fulfill({status:data.status,body:data.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
  }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}});
  const p=await ctx.newPage();p.on('pageerror',e=>errors.push(e.message));p.setDefaultTimeout(45000);await p.goto(start);
  await p.locator('#portfolio-fiscal-reports[data-ready=true]').waitFor();return {ctx,p,errors};
 }
 const checks=p=>p.locator('#portfolio-fiscal-pair-rows').getByRole('checkbox'), picked=p=>p.locator('#portfolio-fiscal-pair-rows input:checked');
 const share=p=>p.getByRole('button',{name:'Open shareable fiscal comparison',exact:true});
 async function goCompare(p){await share(p).click();await p.locator('#content[data-ready="fiscal-evidence"]').waitFor();assert(p.url().includes('#fiscal-evidence?'));}

 const widths=[],controls=[];
 try{
 for(const w of [360,390,768,1024,1440,1920,2560,3440]){
  const {ctx,p,errors}=await open(w);assert.equal(await p.locator(selector).inputValue(),'');
  await p.locator(selector).selectOption(group);await checks(p).first().check();await checks(p).nth(1).check();
  const labels=await picked(p).evaluateAll(a=>a.map(x=>x.getAttribute('aria-label')));assert.equal(labels.length,2);
  assert.equal(p.url(),start);await goCompare(p);const compareURL=p.url();
  for(const label of labels)assert(compareURL.includes(label.match(/report (\d+)$/)[1]));
  await p.goBack();await p.locator(selector).waitFor();assert.equal(await p.locator(selector).inputValue(),group);
  assert.deepEqual(await picked(p).evaluateAll(a=>a.map(x=>x.getAttribute('aria-label'))),labels);
  if(w===390){const snap=await p.screenshot({type:'jpeg',quality:40});const raw=snap.toString('base64');for(let i=0;i<raw.length;i+=1400)console.log('PX '+raw.slice(i,i+1400)+' END');}
  assert(await share(p).isEnabled());assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  if(w===390||w===1440){
   await p.goForward();await p.locator('#content[data-ready="fiscal-evidence"]').waitFor();assert.equal(p.url(),compareURL);await p.goBack();await checks(p).first().waitFor();
   const exact=p.locator('#portfolio-fiscal-pair-rows').getByRole('link',{name:/^\d+$/}).first(), href=await exact.getAttribute('href');assert(decodeURIComponent(href).includes('return=#portfolio-evidence?fiscal=1&source=nursing&state=WI'));
   await exact.click();await p.waitForURL(u=>u.hash.startsWith('#historical-report?'));await p.locator('#content[data-ready="historical-report"]').waitFor();await p.goBack();await checks(p).first().waitFor();assert.equal(await picked(p).count(),2);
   await p.reload();await checks(p).first().waitFor();assert.equal(await picked(p).count(),2);
   await p.goto(start+'&fiscal_coverage=followup');await p.locator(selector).waitFor();assert.equal(await p.locator(selector).inputValue(),'');
   await p.goto(start);await checks(p).first().waitFor();assert.equal(await picked(p).count(),2);
   await checks(p).nth(2).check();await checks(p).nth(3).check();await checks(p).nth(4).click();assert.equal(await picked(p).count(),4);assert(!await checks(p).nth(4).isChecked());
   const removed=labels[0].match(/WI (\d{6})\)/)[1];await p.evaluate(ccn=>{const k='facilitysignal.public.portfolio.v1';localStorage.setItem(k,JSON.stringify(JSON.parse(localStorage.getItem(k)).filter(r=>r.ccn!==ccn)));},removed);
   await p.reload();await checks(p).first().waitFor();assert.equal(await checks(p).count(),4);assert.equal(await picked(p).count(),3);
  }
  assert.deepEqual(errors,[]);widths.push(w);await ctx.close();
 }
 for(const [tag,opts] of [['denied-session-storage',{deny:true}],['invalid-session-json',{session:'{'}],['stale-report-id',{session:JSON.stringify({scope:new URL(start).hash,group,ids:[seed[0].source+':WI:'+seed[0].ccn+'|0000000']})}],['source-503',{unavailable:true}]]){
  const {ctx,p,errors}=await open(390,opts);
  if(opts.unavailable){assert.equal(await checks(p).count(),0);assert.equal(await share(p).count(),0);await p.getByText('Report source unavailable',{exact:true}).first().waitFor();}
  else {
   if(tag==='stale-report-id'){await checks(p).first().waitFor();assert.equal(await picked(p).count(),0);}else assert.equal(await p.locator(selector).inputValue(),'');
   await p.locator(selector).selectOption(group);await checks(p).first().check();await checks(p).nth(1).check();assert(await share(p).isEnabled());
   if(opts.deny)await p.getByText('This tab could not remember the selection.',{exact:false}).waitFor();
  }
  assert.deepEqual(errors,[]);await ctx.close();controls.push(tag);
 }
 console.log('RESULT '+JSON.stringify({runtime:ref,liveAssets,widths,controls,group,verifiedRecords:a.map(r=>[r.ccn,r.report_key])}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});