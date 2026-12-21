
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="8fe2ba46733c1dae3e95e676e76e17201942d4a7",pins={"product/client.css":"20f733e16c2d5e87be28326d3984433a43065d35","product/index.html":"56477f3807c5ef71766e027099f315849d7a913b","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"f945ee2366a8ab2292ce0c519b3a5fdf779d3320"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
(async()=>{
const liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200,p);assert.equal(l.status,200,p);assert.equal(git(a.body),v,p);liveAssets[p]=git(l.body);if(p.endsWith('.js'))new(require('node:vm').Script)(a.body.toString())}
const ht=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(ht.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));
const script=(await file(raw+'product/product.js')).body.toString();
const pin=script.match(/hospice:\["[^"]*","[^"]*",\d+,"([a-f0-9]{64})"/)?.[1];assert(pin);
const [a,b]=await Promise.all([get('web/public-directory/nursing.json','36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce'),get('web/public-directory/hospice.json',pin)]);
const named=(rows,r)=>({source:rows.source,state:r.state,ccn:r.ccn,name:r.name,release:rows.release});
const one=named(a,a.records.find(r=>r.state==='AK')),two=named(b,b.records.find(r=>r.state==='CA')),three=named(a,a.records.find(r=>r.state==='NY'));
const ID=({source,state,ccn})=>({source,state,ccn}),fmt={format:'facilitysignal.public-portfolio.v1'},key='facilitysignal.public.portfolio.v1';
const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
const start=base+'product/#portfolio?source=nursing&state=AK',wds=[],controls=[];
async function open(w,seed,fail=''){
 const ctx=await browser.newContext({viewport:{width:w,height:930},acceptDownloads:true,serviceWorkers:'block'}),errors=[],requested=[];
 await ctx.addInitScript(({key,seed})=>{if(!sessionStorage.getItem('qa-init')){localStorage.setItem(key,JSON.stringify(seed));sessionStorage.setItem('qa-init','1')}},{key,seed});
 await ctx.route('**/*',async r=>{try{const u=new URL(r.request().url()),p=u.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');
 if(u.origin!=='http://localhost:8120')return await r.abort();assert.equal(r.request().method(),'GET');assert(!r.request().postData());requested.push(p);
 if(p===fail)return r.fulfill({status:503,body:'controlled pinned-source failure'});
 const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+u.search):{status:404,body:Buffer.from('')};await r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
 }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}});
 const p=await ctx.newPage();p.setDefaultTimeout(35000);p.on('pageerror',e=>errors.push(e.message));await p.goto(start);await p.locator('#portfolio-backup summary').click();
 return {ctx,p,errors,requested};
}
const panel=p=>p.locator('#portfolio-backup'),status=p=>panel(p).getByRole('status'),save=p=>panel(p).getByRole('button',{name:'Add verified providers'});
const stored=p=>p.evaluate(k=>JSON.parse(localStorage.getItem(k)),key);
async function pick(p,f){await panel(p).locator('input[type=file]').setInputFiles({name:'test.json',mimeType:'application/json',buffer:Buffer.from(typeof f==='string'?f:JSON.stringify(f))});}
const inbox=(records)=>({...fmt,records});
async function msg(p,ok){await status(p).filter({hasText:ok}).waitFor()}
try{
 for(const w of [360,390,640,768,1024,1440,1920]){
  const {ctx,p,errors,requested}=await open(w,[one,two]);const evt=p.waitForEvent('download');await panel(p).getByRole('button',{name:'Download portfolio backup'}).click();const d=await evt,st=await d.createReadStream(),bb=[];for await(const b of st)bb.push(b);
  assert.equal(d.suggestedFilename(),'facilitysignal-portfolio-backup.json');assert.deepEqual(JSON.parse(Buffer.concat(bb).toString('utf8')),inbox([ID(one),ID(two)]));assert(!requested.includes('web/public-directory/hospice.json'));
  await pick(p,inbox([ID(one),ID(two),ID(three)]));await msg(p,'1 verified to add · 2 already saved');assert.deepEqual(await stored(p),[one,two]);
  const t=p.locator('#portfolio-backup-preview');assert.equal(await t.locator('tbody tr').count(),1);assert((await t.innerText()).includes(three.name));assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  if([390,1440].includes(w)){await status(p).scrollIntoViewIfNeeded();console.log('SCREEN'+w+' '+(await p.screenshot({type:'jpeg',quality:40,clip:{x:0,y:0,width:w,height:670}})).toString('base64'))}
  await save(p).click();await msg(p,'1 provider added.');assert.deepEqual(await stored(p),[one,two,three]);assert(!await save(p).isEnabled());
  await panel(p).getByRole('link',{name:'View updated portfolio'}).click();await p.waitForURL(u=>u.hash==='#portfolio');
  await p.waitForFunction(()=>document.querySelectorAll('#portfolio-list tbody tr').length===3);await p.reload();await p.locator('#portfolio-list tbody tr').last().waitFor();assert.deepEqual(await stored(p),[one,two,three]);
  assert.deepEqual(errors,[]);wds.push(w);await ctx.close();
 }
 const {ctx,p,errors}=await open(390,[one]);
 const bad='000000';assert(!a.records.some(x=>x.state==='AK'&&x.ccn===bad));
 for(const [k,f,m] of [
 ['malformed','{','Not a valid portfolio JSON file'],
 ['oversize',' '.repeat(16385),'Backup is too large'],
 ['wrong-version',{format:'old',records:[ID(one)]},'Unsupported backup format'],
 ['notes-not-admitted',inbox([{...ID(two),notes:'unexpected'}]),'Invalid provider identifier'],
 ['numeric-id',inbox([{...ID(two),ccn:1000}]),'Invalid provider identifier'],
 ['duplicate',inbox([ID(two),ID(two)]),'Duplicate provider identifiers'],
 ['unmatched-atomic',inbox([ID(two),{...ID(one),ccn:bad}]),'no longer match'],
 ['duplicates-idempotent',inbox([ID(one)]),'0 verified to add · 1 already saved']]){
 await pick(p,f);await msg(p,m);assert(!await save(p).isEnabled());assert.deepEqual(await stored(p),[one]);controls.push(k)
 }
 assert.deepEqual(errors,[]);await ctx.close();
 const capped=a.records.filter(r=>r.ccn!==three.ccn||r.state!==three.state).slice(0,100).map(r=>named(a,r));
 const full=await open(390,capped);await pick(full.p,inbox([ID(three)]));await msg(full.p,'exceeds the 100-provider');assert.deepEqual(await stored(full.p),capped);assert.deepEqual(full.errors,[]);await full.ctx.close();controls.push('capacity-atomic');
 const offline=await open(390,[one],'web/public-directory/hospice.json');await pick(offline.p,inbox([ID(three),ID(two)]));await msg(offline.p,'required public directory could not be verified');assert.deepEqual(await stored(offline.p),[one]);assert.deepEqual(offline.errors,[]);await offline.ctx.close();controls.push('source-failure-atomic');
 console.log('RESULT '+JSON.stringify({runtime:ref,liveAssets,widths:wds,controls,fixtures:[ID(one),ID(two),ID(three)]}));
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
