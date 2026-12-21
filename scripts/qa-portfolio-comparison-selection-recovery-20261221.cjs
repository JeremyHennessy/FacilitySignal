
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="d052e116aea3414f78525d76e1acb1dc55a51740",pins={"product/client.css":"c97ed5667c5fea79f106af4e340b4993eef1b10b","product/index.html":"2e0fa0a201f9f1c5cc268d6cdb3c48cdb4762502","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"0c64e0cabf646c424e9936da65b47f8415e342f3"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
(async()=>{
 const d=await get('web/public-directory/hospital.json','222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a');
 const saved=[...d.records.filter(x=>x.state==='TX').slice(0,6),...d.records.filter(x=>x.state==='OK').slice(0,2)].map(({ccn,name,state})=>({source:'hospital',ccn,name,state,release:d.release}));
 const state='facilitysignal.public.portfolio.compare-selection.v1',records='facilitysignal.public.portfolio.v1';
 const home=base+'product/?utm_campaign=fixture#portfolio?source=hospital&state=TX',ok=base+'product/?utm_campaign=fixture#portfolio?source=hospital&state=OK';
 const liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200,p);assert.equal(l.status,200,p);assert.equal(git(a.body),v,p);liveAssets[p]=git(l.body);if(p.endsWith('.js'))new(require('node:vm').Script)(a.body.toString())}
 const html=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(html.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 async function open(w,seed=null,deny=false){
 const ctx=await browser.newContext({viewport:{width:w,height:900},serviceWorkers:'block',acceptDownloads:true});const errors=[];
 await ctx.addInitScript(({saved,records,state,seed,deny})=>{
   if(localStorage.getItem(records)===null)localStorage.setItem(records,JSON.stringify(saved));
   if(seed!==null&&sessionStorage.getItem(state)===null)sessionStorage.setItem(state,seed);
   if(deny){const f=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(this===sessionStorage&&k===state)throw new DOMException('Denied','SecurityError');return f.call(this,k,v)}}
 },{saved,records,state,seed,deny});
 await ctx.route('**/*',async r=>{try{const u=new URL(r.request().url()),p=u.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');
 if(u.origin!=='http://localhost:8120')return r.abort();const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+u.search):{status:404,body:Buffer.from('')};
 await r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
 }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}});
 const p=await ctx.newPage();p.setDefaultTimeout(26000);p.on('pageerror',e=>errors.push(e.message));return {ctx,p,errors}}
 const box=p=>p.locator('#portfolio-list'),chosen=p=>box(p).locator('input[type=checkbox]:checked'),go=p=>p.getByRole('button',{name:'Compare selected',exact:true}),checks=p=>box(p).locator('input[type=checkbox]');
 async function cmp(p){await go(p).click();await p.getByRole('heading',{name:'Compare exact source records',exact:true}).waitFor()}
 async function at(p,count){await box(p).waitFor();assert.equal(await chosen(p).count(),count);assert.equal(await go(p).isDisabled(),count<2)}
 async function csv(p){const down=p.waitForEvent('download');await p.getByRole('button',{name:'Export filtered portfolio CSV',exact:true}).click();const d=await down,a=[],stream=await d.createReadStream();for await(const buf of stream)a.push(buf);return parse(Buffer.concat(a).toString('utf8').replace(/^\uFEFF/,''))}
 const widths=[],controls=[];
 try{
 for(const w of [360,390,640,768,1024,1440,1920]){
  const {ctx,p,errors}=await open(w);await p.goto(home);await at(p,0);
  await checks(p).nth(0).check();await checks(p).nth(1).check();await at(p,2);const expectation=await chosen(p).evaluateAll(a=>a.map(v=>v.getAttribute('aria-label')));assert(!new URL(p.url()).hash.includes(saved[0].ccn));
  await cmp(p);await p.goBack();await at(p,2);assert.deepEqual(await chosen(p).evaluateAll(a=>a.map(v=>v.getAttribute('aria-label'))),expectation);
  await p.goForward();await p.getByRole('heading',{name:'Compare exact source records',exact:true}).waitFor();
  await p.getByRole('link',{name:'Back to portfolio',exact:true}).click();await at(p,2);
  await p.reload();await at(p,2);assert.equal(await p.evaluate(k=>localStorage.getItem(k),records),JSON.stringify(saved));
  assert((await p.evaluate(()=>document.documentElement.scrollWidth))<=w+1);
  if([390,1440].includes(w)){
   const out=await csv(p);assert.equal(out.length,7);assert(!out[0].some(x=>/select/i.test(x)));
   await p.getByRole('button',{name:'Clear selection',exact:true}).scrollIntoViewIfNeeded();
   console.log('SCREEN'+w+' '+(await p.screenshot({type:'jpeg',quality:38,clip:{x:0,y:0,width:w,height:530}})).toString('base64'));
  }
  await p.getByRole('button',{name:'Clear selection',exact:true}).click();await at(p,0);
  assert.deepEqual(errors,[]);widths.push(w);await ctx.close()
 }
 {
  const {ctx,p,errors}=await open(390);await p.goto(home);await at(p,0);
  for(let i=0;i<4;i++)await checks(p).nth(i).check();
  await checks(p).nth(4).click();await at(p,4);await p.getByRole('status').filter({hasText:'Four providers are already selected'}).waitFor();
  await p.goto(ok);await at(p,0);await p.goBack();await at(p,4);
  await box(p).locator('tbody tr').first().getByRole('button',{name:'Remove',exact:true}).click();await at(p,3);
  assert(!await p.evaluate(({k,id})=>JSON.parse(sessionStorage.getItem(k)).picks.some(i=>i.endsWith(':'+id)),{k:state,id:saved[0].ccn}));
  const other=await ctx.newPage();await other.goto(home);await at(other,0);await other.close();
  assert.deepEqual(errors,[]);await ctx.close();controls.push('four-cap-scope-removal-new-tab');
 }
 for(const seed of ['not-json',JSON.stringify({source:'hospital',state:'TX',picks:['hospital:TX:'+saved[0].ccn,'hospital:TX:'+saved[0].ccn]}),JSON.stringify({source:'hospital',state:'TX',picks:['hospital:OK:'+saved[6].ccn,'hospital:TX:000000']})]){
  const {ctx,p,errors}=await open(390,seed);await p.goto(home);await at(p,0);assert.deepEqual(errors,[]);await ctx.close()
 }
 controls.push('malformed-duplicate-hidden-stale-ignored');
 {
  const {ctx,p,errors}=await open(390,null,true);await p.goto(home);await at(p,0);await checks(p).first().check();await checks(p).nth(1).check();await at(p,2);await p.getByRole('status').filter({hasText:'This tab could not remember the selection'}).waitFor();
  await cmp(p);await p.goBack();await at(p,0);assert.deepEqual(errors,[]);await ctx.close();controls.push('storage-denied-keeps-manual-comparison');
 }
 console.log('RESULT '+JSON.stringify({runtime:ref,liveAssets,widths,controls,fixtures:saved.map(r=>[r.state,r.ccn])}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
