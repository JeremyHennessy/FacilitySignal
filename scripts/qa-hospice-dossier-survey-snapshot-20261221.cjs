
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="23faec9fcb947485200f2441701bf3e7dae9ba99",pins={"product/client.css":"c97ed5667c5fea79f106af4e340b4993eef1b10b","product/index.html":"4b956e7833d2ea023119320bf622751de6b532fc","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"68243c0a4617622c59899aa150eb50f4541e62d2"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
(async()=>{
 const mf='web/cms-qcor-hospice/manifest.json',dd='web/public-directory/hospice.json';
 const [m,dir]=await Promise.all([get(mf,'2c68f65cd425f22763d4ac5c652e702a12869124d00ca57058ac480e1dd895d3'),get(dd,'3e1cf8b371d40e78ad387a76da5487115c455279087b7672a21bfdc3847b1bb4')]);
 const liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200,p);assert.equal(l.status,200,p);assert.equal(git(a.body),v,p);liveAssets[p]=git(l.body);if(p.endsWith('.js'))new(require('node:vm').Script)(a.body.toString())}
 const ht=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(ht.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));
 const spec={ 'State Agency':'posted_state_agency_factual_review_candidate',ACHC:'posted_ao_factual_review_candidate',TJC:'posted_ao_factual_review_candidate' };
 const shards=await Promise.all(['TX','CA','FL'].map(async st=>{
  const path='web/cms-qcor-hospice/shards/'+st+'.json', d=await get(path,m.shards[st].sha256);assert.equal(d.source_sha256,m.source.source_sha256);
  const by=new Map();
  for(const x of d.rows){if(x[28]!==true||x[1]!==st)continue;if(!by.has(x[4]))by.set(x[4],[]);by.get(x[4]).push(x)}
  const fixtures=dir.records.filter(x=>x.state===st).map(r=>{
   const rows=by.get(r.ccn)??[],verified=new Map();
   for(const x of rows){
    if(x[5]!=='documented_same_state'||x[11]!=='qualified'||x[12]!=='prior_qualified'||x[27]!=='hospice_directory_candidate'||spec[x[6]]!==x[26]||!Object.hasOwn(spec,x[6])||!x[10]||x[10].length>64||!/^[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*$/.test(x[10])||x[9]<'2021-10-01'||x[9]>'2026-09-30'||x[6]!=='State Agency'&&x[9]<'2022-10-01')continue;
    const p={state:st,ccn:r.ccn,event:x[10],date:x[9],reporter:x[6],edition:d.source_sha256},k=[p.date,p.event,p.reporter].join('|');verified.set(k,p);
   }
   const groups=[...verified.values()].sort((a,b)=>b.date.localeCompare(a.date)||a.event.localeCompare(b.event)||a.reporter.localeCompare(b.reporter));
   const latest=groups.filter(g=>g.date===groups[0].date),stats={
    tags:rows.filter(x=>x[23]==='nonmemo_tag').length,memos:rows.filter(x=>x[23]==='memo').length,'no-tag':rows.filter(x=>x[23]==='no_tag_reported').length,'reported-ij':rows.filter(x=>String(x[21]??'').trim().toLowerCase()==='yes').length,groups:groups.length,last:latest[0]?.date??'Unavailable'};
   return {state:st,ccn:r.ccn,name:r.name,path,stats,latest,rows:rows.length};
  });return {fixtures,path,size:d.rows.length}
 }));
 const items=shards.flatMap(x=>x.fixtures),tied=items.filter(x=>x.latest.length>1&&x.stats['reported-ij']>0).sort((a,b)=>b.rows-a.rows)[0]??items.filter(x=>x.latest.length>1).sort((a,b)=>b.rows-a.rows)[0];
 const positive=items.find(x=>x.stats['reported-ij']>0), tagMissing=items.find(x=>x.stats['no-tag']>0&&x.latest.length);
 const plain=items.find(x=>x.state===tied?.state&&x.rows===0),unqualified=items.find(x=>x.rows>0&&!x.latest.length),absent=dir.records.find(x=>!Object.hasOwn(m.shards,x.state));
 assert(tied&&plain&&tied.stats.tags&&tied.stats.memos);
 const anchor=(x,q={})=>base+'product/?utm_campaign=hospice#facility?'+new URLSearchParams({source:'hospice',state:x.state,ccn:x.ccn,...q});
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 async function open(w,fail=''){
  const ctx=await browser.newContext({viewport:{width:w,height:900},serviceWorkers:'block'}),errors=[],requests=[];
  await ctx.route('**/*',async r=>{try{const t=new URL(r.request().url()),p=t.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(t.origin!=='http://localhost:8120')return await r.abort();requests.push(p);
   if(p===fail)return r.fulfill({status:503,body:'public source fixture unavailable'});
   const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+t.search):{status:404,body:Buffer.from('')};
   await r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
  }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}});
  const p=await ctx.newPage();p.setDefaultTimeout(30000);p.on('pageerror',e=>errors.push(e.message));return {ctx,p,errors,requests}
 }
 const summary=p=>p.locator('#hospice-dossier-summary');
 async function check(p,f,st='qualified'){
  const card=p.locator('#hospice-dossier-summary[data-state="'+st+'"]');await card.waitFor();
  if(st!=='qualified'&&st!=='no_exact_group'){assert.equal(await card.locator('[data-hospice-metric]').count(),0);return}
  for(const [k,v] of Object.entries(f.stats)){
    const val=await card.locator('[data-hospice-metric="'+k+'"] dd').innerText();
    assert.equal(val,k==='groups'&&!v?'No qualified event key':typeof v==='number'?new Intl.NumberFormat('en-US').format(v):v);
  }
  const link=await card.locator('li a').evaluateAll(a=>a.map(x=>Object.fromEntries(new URLSearchParams(x.hash.split('?')[1]))));assert.deepEqual(link,f.latest);
  assert.equal(Number(await p.locator('#hospice-results').getAttribute('data-rows')),f.rows);
 }
 const widths=[],controls=[];
 try{
  for(const w of (process.env.FS_QA_HOSPICE_CONTROLS_ONLY?[]:[360,390,640,768,1024,1440,1920])){
   const {ctx,p,errors,requests}=await open(w);
   await p.goto(anchor(tied));await check(p,tied);
   assert.equal(requests.filter(x=>x===tied.path).length,1);
   assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
   if(w===390||w===1440){
    await summary(p).scrollIntoViewIfNeeded();console.log('SCREEN'+w+' '+(await p.screenshot({type:'jpeg',quality:40,clip:{x:0,y:0,width:w,height:650}})).toString('base64'));
    const l=summary(p).locator('li a').first();const h=await l.getAttribute('href');await l.click();await p.waitForURL(u=>u.hash===h);
    await p.locator('#content[data-ready="hospice-regulatory"]').waitFor();assert((await p.locator('#content').innerText()).includes(tied.latest[0].event));
    await p.goBack();await check(p,tied);await summary(p).getByText('Open the underlying hospice source observations',{exact:true}).click();assert(await p.locator('#hospice-regulatory-history').isVisible())
   }
   assert.deepEqual(errors,[]);widths.push(w);await ctx.close();
  }
  {
   const {ctx,p,errors,requests}=await open(390);
   await p.goto(anchor(plain));await check(p,plain,'no_record');controls.push('verified-no-record-no-count');
   if(unqualified){await p.goto(anchor(unqualified));await check(p,unqualified,'no_exact_group');controls.push('observations-without-qualified-group')}
   if(positive){await p.goto(anchor(positive));await check(p,positive,positive.latest.length?'qualified':'no_exact_group');controls.push('reported-ij-positive-source-literal')}
   if(tagMissing){await p.goto(anchor(tagMissing));await check(p,tagMissing);controls.push('separate-no-reported-tag-measure')}
   if(absent){await p.goto(anchor(absent));await check(p,absent,'jurisdiction_absent');controls.push('missing-jurisdiction-no-count')}
   await p.goto(anchor({state:'OK',ccn:tied.ccn}));await p.locator('#content[data-ready="error"]').waitFor();assert.equal(await summary(p).count(),0);controls.push('wrong-state-refused');
   assert.deepEqual(errors,[]);await ctx.close()
  }
  {
   const {ctx,p,errors}=await open(390,tied.path);await p.goto(anchor(tied));await check(p,tied,'source_unavailable');
   assert.equal(await p.locator('#hospice-regulatory-history[data-ready="error"]').count(),1);controls.push('shard-503-no-count');
   assert.deepEqual(errors,[]);await ctx.close()
  }
  console.log('RESULT '+JSON.stringify({runtime:ref,liveAssets,widths,controls,shards:shards.map(x=>[x.path,x.size]),tied,plain,positive:positive??null,tagMissing:tagMissing??null,unqualified:unqualified??null,absent:absent?[absent.state,absent.ccn]:null}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
