
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="eceaa2d710424f2fffc01e25518c63d885cc00be",pins={"product/client.css":"c8762ab123710f51a6f48451d986ef1897e9dff0","product/index.html":"e77e30db5b333a24a9c0868310a2834feab6ac49","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"ec4a258b4226290488cf4cbbf267c8a6daec582c"};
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
 const fixtures=[],by={};
 for(const type of ['nursing','hospital']){
  const [form,h,d]=cms[type],directory=await get('web/public-directory/'+type+'.json',d),pack=await get('web/hcris-capacity/'+form+'.json',h);
  const K=r=>r.state+':'+r.ccn,ct=new Map(),groups=new Map(),idx=new Map(directory.records.map(r=>[K(r),r]));
  for(const r of pack.records)ct.set(K(r),(ct.get(K(r))??0)+1);
  const G=r=>r.period_begin+'|'+r.period_end;
  for(const r of pack.records)if(ct.get(K(r))===1){const g=groups.get(G(r))??[];g.push(r);groups.set(G(r),g);}
  const group=[...groups].find(([_,v])=>new Set(v.map(r=>r.state)).size>=5);assert(group);
  const selected=Array.from(new Map(group[1].map(r=>[r.state,r])).values()).slice(0,5);
  const extra=pack.records.find(r=>ct.get(K(r))===1&&G(r)!==group[0]);assert(extra);
  const pick=r=>({source:type,state:r.state,ccn:r.ccn,name:idx.get(K(r)).name,release:directory.release});
  const fi=selected.map(pick);fixtures.push(...fi,pick(extra));by[type]={form,h,selected,extra,fi,key:type+'|'+group[0],other:pick(extra)};
 }
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 const out={runtime:ref,liveAssets,widths:[],controls:[],matching:{}};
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

 const scope=base+'product/?utm_source=isolatedqa#portfolio-evidence?fiscal=1';
 const ready=p=>p.locator('#portfolio-fiscal-reports[data-ready=true]');
 const pair=p=>p.locator('#portfolio-fiscal-pairs');
 const chosen=p=>p.getByRole('combobox',{name:'Comparable report group',exact:true});
 const run=p=>p.getByRole('button',{name:'Open shareable fiscal comparison',exact:true});
 const heading=p=>p.getByRole('heading',{level:1});
 try{
  for(const [i,width] of [390,768,1024,1440,1920,2560,3440].entries()){
   const type=i%2?'hospital':'nursing',g=by[type],t=await open(width);
   try{
    const p=t.p;await p.goto(scope);await ready(p).waitFor();
    const groups=await chosen(p).locator('option').evaluateAll(o=>o.map(x=>x.value).filter(Boolean));assert.deepEqual(groups.sort(),Object.values(by).map(x=>x.key).sort());
    await chosen(p).selectOption(g.key);
    const boxes=pair(p).getByRole('checkbox');assert.equal(await boxes.count(),5);
    assert(await run(p).isDisabled());await boxes.nth(0).focus();await p.keyboard.press('Space');assert(await boxes.nth(0).isChecked());assert(await run(p).isDisabled());
    await boxes.nth(1).check();assert(!(await run(p).isDisabled()));
    if(i===0){await boxes.nth(2).check();await boxes.nth(3).check();await boxes.nth(4).click();assert(!(await boxes.nth(4).isChecked()));assert((await pair(p).innerText()).includes('Only four providers'));await boxes.nth(2).uncheck();await boxes.nth(3).uncheck();out.controls.push('four-provider-limit');}
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    const labels=await boxes.evaluateAll(bs=>bs.filter(x=>x.checked).map(x=>x.getAttribute('aria-label')));
    const rows=g.selected.filter(x=>labels.some(l=>l.includes('('+x.state+' '+x.ccn+'), report '+x.report_key)));
    assert.equal(rows.length,2);assert(new Set(rows.map(x=>x.state)).size===2);
    await run(p).click();await p.locator('#public-fiscal-evidence-brief').waitFor();
    const cur=new URL(p.url()),q=new URLSearchParams(cur.hash.split('?')[1]);
    assert.equal(q.get('source'),type);assert.deepEqual(q.get('reports').split('|').sort(),rows.map(r=>r.state+':'+r.ccn+':'+r.report_key).sort());
    assert.equal(q.get('edition').split('.')[0],g.h);
    assert((await heading(p).innerText()).length>0);
    const share=new URL(await p.getByRole('textbox',{name:'Exact public comparison link'}).inputValue());
    assert.equal(share.search,'');assert.equal(share.hash,cur.hash);
    if(i===1){const fresh=await open(width,null,[]);try{await fresh.p.goto(share.href);await fresh.p.locator('#public-fiscal-evidence-brief').waitFor();out.controls.push('shared-link-no-local-portfolio');}finally{await fresh.c.close()}}
    await p.goBack();await ready(p).waitFor();assert(new URL(p.url()).hash.startsWith('#portfolio-evidence'));
    out.widths.push(width);out.matching[type]=rows.map(r=>[r.state,r.ccn,r.report_key,r.period_begin,r.period_end]);
    assert.deepEqual(t.errors,[]);
   }finally{await t.c.close()}
  }
  const missing=await open(390,null,[by.hospital.fi[0],by.hospital.other,by.nursing.fi[0]]);
  try{await missing.p.goto(scope);await ready(missing.p).waitFor();assert((await pair(missing.p).innerText()).includes('No verified pairs share'));assert.equal(await chosen(missing.p).count(),0);out.controls.push('cross-form-or-period-never-pairs');}finally{await missing.c.close()}
  const loss=await open(390,'web/hcris-capacity/hospital.json');
  try{await loss.p.goto(scope);await ready(loss.p).waitFor();assert.deepEqual(await chosen(loss.p).locator('option').evaluateAll(o=>o.map(x=>x.value).filter(Boolean)),[by.nursing.key]);out.controls.push('one-source-outage-keeps-other-form');}finally{await loss.c.close()}
 }finally{await browser.close()}
 console.log(JSON.stringify(out));
})().catch(e=>{console.error(e.stack);process.exitCode=1});
