
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="430ab4acf235a0aa81be50ef648482eea5a6d872",pins={"product/index.html":"73611ea1886feeff818881513d630c03665ec0a0","product/product.js":"3ab613903a98c79ab57181a7c66f264c98a3c5b4","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const em='web/cms-qcor-emtala/', manifestSha='3f031da1b74a89b68b8c234f8833fe80f9010e4ed21cc60d96f2288778757713';
const cached=new Map(), file=(u)=>{if(!cached.has(u))cached.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cached.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
(async()=>{
 const verified={};for(const [p,h] of Object.entries(pins)){const r=await file(raw+p);assert.equal(r.status,200,p);assert.equal(git(r.body),h,p);verified[p]=sha(r.body)}
 const mr=await file(raw+em+'manifest.json');assert.equal(sha(mr.body),manifestSha);const m=JSON.parse(mr.body);
 const edition=m.source.source_sha256,state='FL',ccn='100080',event='FYOD11',date='2026-04-07';
 let source;const active=[];for(const key of Object.keys(m.shards).filter(k=>k.startsWith('FL-'))){const p=em+'shards/'+key+'.json',r=await file(raw+p);assert.equal(sha(r.body),m.shards[key].sha256);const gx=JSON.parse(r.body).records[ccn];if(gx){assert(!source);source=gx;}active.push(p)}
 const group=source.rows.filter(x=>x[1]===event&&x[2]===date).sort((a,b)=>a[0]-b[0]);assert(group.length>0);const chosen=group.at(-1);
 const target=base+'product/?utm_source=browser_qa', exact='#emtala-regulatory?'+new URLSearchParams({ccn,state,event,date,edition}), dossier='#facility?'+new URLSearchParams({source:source.directory_sources[0],state,ccn});
 const b=await chromium.launch({...(process.env.BROWSER_EXECUTABLE ? {executablePath:process.env.BROWSER_EXECUTABLE} : {}),chromiumSandbox:true,timeout:15000});
 try{
 const results=[];
 for(const width of [768,390,1024,1440,1920,2560,3440]){
  const ctx=await b.newContext({viewport:{width,height:900},acceptDownloads:true});
  try{
  const errs=[],routeFailures=[];
  await ctx.route('**/*',async route=>{const u=new URL(route.request().url());const p=u.pathname.replace(/^\/FacilitySignal\//,'').replace(/^product\/$/,'product/index.html');
   if(u.origin!=='http://localhost:8120'||!u.pathname.startsWith('/FacilitySignal/')){await route.abort();return;}
   try{const a=pins[p]||p===em+'manifest.json'||active.includes(p)?raw:live;if(a===live&&!p.startsWith('web/')){await route.abort();return}
    const f=await file(a+p);if(f.status!==200)routeFailures.push([p,f.status]);await route.fulfill({status:f.status,body:f.body,contentType:p.endsWith('.js')?'application/javascript':p.endsWith('.css')?'text/css':p.endsWith('.json')?'application/json':'text/html'});
   }catch(err){routeFailures.push([p,String(err)]);await route.abort();}
  });
  const page=await ctx.newPage();page.on('pageerror',e=>errs.push(String(e)));
  const wait=(s)=>page.locator(s).waitFor({state:'visible',timeout:20000}), ready=(x)=>wait('main[data-ready="'+x+'"]');
  await page.goto(target+dossier);await ready('facility');
  const evidence=page.locator('#emtala-qcor-history[data-ready=true]');
  await evidence.getByRole('link',{name:event,exact:true}).first().click();await ready('emtala-regulatory');assert.equal(new URL(page.url()).hash,exact);
  const panel='#emtala-qcor-history[data-ready=exact-event]';await wait(panel);
  const csvPromise=page.waitForEvent('download',{timeout:10000});await page.getByRole('button',{name:'Export exact EMTALA event (CSV)',exact:true}).click();
  const dw=await csvPromise, csv=parse(require('node:fs').readFileSync(await dw.path(),'utf8'));const header=csv.shift();assert.equal(csv.length,group.length);
  const at=key=>{const i=header.indexOf(key);assert(i>=0,key);return i};
  let share;for(let i=0;i<group.length;i++){const row=csv[i];assert.equal(row[at('source_sha256')],edition);assert.deepEqual(m.source.fields.map(k=>row[at(k)]),group[i].map(v=>v==null?'':String(v)));const url=new URL(row[at('exact_finding_url')]);assert.equal(url.search,'');assert.equal(url.hash,exact+'&ordinal='+group[i][0]);share=url.href}
  assert.equal(await page.getByRole('list',{name:'Exact retained EMTALA finding rows'}).isVisible(),width<=800);
  await page.reload();await ready('emtala-regulatory');await wait(panel);await page.goto(share);await ready('emtala-regulatory');
  const selected='#emtala-selected-finding';await wait(selected);assert.equal(await page.locator(selected+' dd').first().innerText(),String(chosen[0]));
  await page.goBack();await ready('emtala-regulatory');await wait(panel);assert.equal(new URL(page.url()).hash,exact);assert.equal(await page.locator(selected).count(),0);
  await page.goBack();await ready('facility');assert.equal(new URL(page.url()).hash,dossier);
  await page.goForward();await ready('emtala-regulatory');assert.equal(new URL(page.url()).hash,exact);
  await page.goForward();await wait(selected);assert.equal(await page.locator(selected+' dd').first().innerText(),String(chosen[0]));
  if(width===390||width===1440){await page.goto(share.replace(/ordinal=\d+$/,'ordinal=99999999'));await wait('#emtala-qcor-history[data-ready=missing-finding]');assert.equal(await page.locator(selected).count(),0);assert.equal(await page.getByRole('button',{name:'Export exact EMTALA event (CSV)',exact:true}).count(),0);await page.goto(share+'&ordinal='+chosen[0]);await ready('error')}
  assert.deepEqual(errs,[]);const scope={width,group:group.length,ordinal:chosen[0],recoveredDossier:true,untaggedExport:true,pageErrors:errs.length,relatedFailures:routeFailures.filter(([p])=>p.startsWith(em))};assert.deepEqual(scope.relatedFailures,[]);results.push(scope);console.log(JSON.stringify(scope));
  }finally{await ctx.close()}
 }
 console.log(JSON.stringify({complete:true,ref,chrome:b.version(),verified,manifestSha,groups:group.map(x=>x[0]),widths:results.map(x=>x.width),networkScope:'exact pinned product and EMTALA assets, other requested data GET from unchanged public production'}));
 }finally{await b.close()}
})().catch(e=>{console.error(e.stack);process.exitCode=1});
