
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="d3efe7c260c827817805a750853258ac8dddff32",pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"7313624807180b280e9b46b505dcf4d2b01e3c60","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"066e122424654ed50fa57858b4afb59ecd55abec"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
(async()=>{
 const liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200,p);assert.equal(l.status,200,p);assert.equal(git(a.body),v,p);liveAssets[p]=git(l.body);if(p.endsWith('.js'))new(require('node:vm').Script)(a.body.toString())}
 const ht=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(ht.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));
 const src={
  nursing:['web/public-directory/nursing.json','36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce'],
  health:['web/public-directory/nursing-health.json','34d86813b4abc6bc6453dbb1cbacec847a0d1d330e0a5de1e622b39f7f4e2707'],
  fire:['web/public-directory/nursing-fire.json','60365b05b5241c289049eaea04c39cecce53ee6aebbfb719b5577a315bdba0f0'],
  cycle:['web/nursing-cycle1-fire-summary.json','7013f208cc98eee164bb67e52b53289012a8a9b004407fda88c5ced255dca5d8'],
  hospice:['web/public-directory/hospice.json','3e1cf8b371d40e78ad387a76da5487115c455279087b7672a21bfdc3847b1bb4']};
 const [nd,hh,ff,cy,hd]=await Promise.all(Object.values(src).map(x=>get(...x)));
 assert.equal(nd.records.length,14686);assert.equal(hh.records.length,14624);assert.equal(ff.records.length,13909);assert.equal(Object.keys(cy.records).length,14686);assert.equal(hd.records.length,6470);
 const hr=i=>i.state+':'+i.ccn, H=new Map(hh.records.map(r=>[hr(r),r.citation_rows])),F=new Map(ff.records.map(r=>[hr(r),r.citation_rows]));
 const full=nd.records.find(r=>H.has(hr(r))&&F.has(hr(r))&&cy.records[r.ccn]===0);
 const gap=nd.records.find(r=>cy.records[r.ccn]!==null&&(!H.has(hr(r))||!F.has(hr(r))));
 const zeroGap=nd.records.find(r=>cy.records[r.ccn]===null);assert(full&&gap&&zeroGap);
 assert(!nd.records.some(r=>r.state===full.state&&r.ccn==='000000'));
 const rec=(d,r)=>({source:d.source,state:r.state,ccn:r.ccn,name:r.name,release:d.release});
 const seed=[rec(nd,full),rec(nd,gap),rec(nd,zeroGap),rec(nd,{state:full.state,ccn:'000000',name:'Unmatched fixture'}),rec(hd,hd.records.find(r=>r.state===full.state)||hd.records[0])];
 assert.equal(seed.length,new Set(seed.map(x=>x.source+hr(x))).size);
 const names=['verified','incomplete','incomplete','unmatched','other'],start=base+'product/#portfolio-evidence',box=p=>p.locator('#portfolio-coverage-review'),widths=[],controls=[];
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 async function open(w,fail='',suffix=''){
  const ctx=await browser.newContext({viewport:{width:w,height:900},serviceWorkers:'block',acceptDownloads:true}),errors=[],reads=[];let failed=Boolean(fail);
  await ctx.addInitScript(a=>localStorage.setItem('facilitysignal.public.portfolio.v1',JSON.stringify(a)),seed);
  await ctx.route('**/*',async r=>{try{const u=new URL(r.request().url()),p=u.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(u.origin!=='http://localhost:8120')return await r.abort();
   reads.push(p);if(p===src.nursing[0])await new Promise(r=>setTimeout(r,150));if(failed&&p===fail)return r.fulfill({status:503,body:'controlled public-source failure'});
   const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+u.search):{status:404,body:Buffer.from('')};
   await r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
  }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}});
  const p=await ctx.newPage();p.setDefaultTimeout(45000);p.on('pageerror',e=>errors.push(e.message));await p.goto(start+suffix);await box(p).waitFor();return {ctx,p,errors,reads,restore:()=>{failed=false}};
 }
 async function result(p){
  const done=p.waitForEvent('download');await box(p).getByRole('button',{name:'Export this evidence review (CSV)'}).click();const d=await done,body=[];for await(const b of await d.createReadStream())body.push(b);
  assert.equal(d.suggestedFilename(),'facilitysignal-portfolio-evidence-review.csv');
  const [header,...rows]=parse(Buffer.concat(body).toString());assert.equal(header.length,18);return rows;
 }
 async function filter(p,val){await box(p).locator('select[name=review]').selectOption(val);await box(p).getByRole('button',{name:'Apply review filter'}).click();await p.waitForURL(u=>u.hash.includes('review='+val));await box(p).locator('select[name=review]').waitFor();assert.equal(await box(p).locator('select[name=review]').inputValue(),val);}
 const rows=p=>p.locator('.portfolio-evidence-records'), row=(p,ccn)=>rows(p).getByRole('row').filter({hasText:ccn});
 try{
  for(const w of [360,390,768,1024,1440,1920,2560,3440]){
   const {ctx,p,errors,reads}=await open(w);const r=await result(p);assert.equal(reads.filter(x=>x===src.nursing[0]).length,1);assert.equal(reads.filter(x=>x===src.hospice[0]).length,1);assert.deepEqual(r.map(x=>[x[2],x[7]]),seed.slice(1,4).map((x,i)=>[x.ccn,names[i+1]]));
   await filter(p,'all');await box(p).locator('.portfolio-gap-list>li').nth(4).waitFor();const rr=await result(p);
   assert.deepEqual(rr.map(x=>[x[2],x[7]]),seed.map((x,i)=>[x.ccn,names[i]]));
   assert.deepEqual(rr[0].slice(9).filter((_,i)=>i%3===0),[String(H.get(hr(full))),String(F.get(hr(full))),'0']);
   assert.equal(rr[2][15],'');assert.equal(rr[3][9],'');assert.equal(rr[4][10],'Not applicable');
   const valid=await row(p,full.ccn).getByRole('link').getAttribute('href');assert(valid.includes('ccn='+full.ccn)&&valid.startsWith('#facility?'));
   const unresolved=await row(p,'000000').getByRole('link').getAttribute('href');assert(unresolved.startsWith('#directory?')&&unresolved.includes('q=000000')&&unresolved.includes('state='+full.state));
   assert.equal(await p.getByRole('button',{name:'Retry unavailable directories'}).count(),0);
   assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
   if([390,1440].includes(w)){
    const link=box(p).getByRole('link',{name:'Find published identifier'}),ref=await link.getAttribute('href');assert(ref.includes('q=000000')&&ref.includes('state='+full.state));await link.click();
    await p.waitForURL(u=>u.hash===ref);await p.getByRole('heading',{name:'Find facilities'}).waitFor();await p.goBack();await box(p).locator('.portfolio-gap-list>li').nth(4).waitFor();
    const dossier=box(p).getByRole('link',{name:'Open regulatory dossier'}).first(),href=await dossier.getAttribute('href');assert(href.includes('ccn='+full.ccn)&&href.includes('regulatory_focus=1')&&decodeURIComponent(href).includes('review=all'));
   }
   await filter(p,'unmatched');await box(p).getByRole('link',{name:'Find published identifier'}).waitFor();assert.deepEqual((await result(p)).map(x=>x[2]),['000000']);assert.deepEqual(errors,[]);widths.push(w);await ctx.close();
  }
  for(const fail of ['fire','nursing']){
   const {ctx,p,errors,reads,restore}=await open(390,src[fail][0],'?review=unavailable');const r=await result(p);assert.equal(reads.filter(x=>x===src.nursing[0]).length,1);
   assert.equal(r.length,fail==='fire'?3:4);assert(r.every(x=>x[7]==='unavailable'&&!x[12]));
   if(fail==='fire'){assert(r.every(x=>x[13]==='Source unavailable'));assert.equal(r[0][15],'0')}
   else assert(r.every(x=>x[6]==='Source unavailable'&&!x[9]));
   assert.deepEqual(errors,[]);controls.push(fail+'-503-not-missing-or-zero');if(fail==='nursing'){
    const retry=p.getByRole('button',{name:'Retry unavailable directories'});assert(await retry.isEnabled());const scope=p.url(), history=await p.evaluate(()=>window.history.length);
    for(const a of seed.filter(x=>x.source==='nursing')){assert.equal(await row(p,a.ccn).getByRole('link').count(),0);}
    assert.equal(await box(p).getByRole('link').count(),0);
    restore();await retry.click();await p.locator('#portfolio-directory-status').filter({hasText:'4 of 5 exact published source records resolved; 0 source unavailable.'}).waitFor();
    await box(p).getByText('No saved records in this review filter.',{exact:false}).waitFor();assert.equal(p.url(),scope);assert.equal(await p.evaluate(()=>window.history.length),history);await p.waitForFunction(()=>document.activeElement?.id==='portfolio-directory-status');
    assert((await row(p,full.ccn).getByRole('link').getAttribute('href')).startsWith('#facility?'));
    assert((await row(p,'000000').getByRole('link').getAttribute('href')).startsWith('#directory?'));assert.equal(reads.filter(x=>x===src.nursing[0]).length,2);controls.push('fresh-navigation-recovers-after-shared-503');}await ctx.close();
  }
  const invalid=await open(390,'','?review=unknown');await box(invalid.p).getByText('Unknown evidence filter.',{exact:false}).waitFor();assert.equal(await box(invalid.p).getByRole('button',{name:'Export this evidence review (CSV)'}).count(),0);await invalid.ctx.close();controls.push('unknown-filter-fails-closed');
  console.log('RESULT '+JSON.stringify({runtime:ref,liveAssets,widths,controls,fixtures:seed.map((x,i)=>[x.source,x.state,x.ccn,names[i]]),expectedDirectoryReadsOnColdRender:1,checkedSources:Object.fromEntries(Object.entries(src).map(([k,[p,hash]])=>[k,hash]))}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
