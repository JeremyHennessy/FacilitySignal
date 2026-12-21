
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="4c7b0335d9d2158a8e1dfcc31e566f29eb928360",pins={"product/client.css":"c97ed5667c5fea79f106af4e340b4993eef1b10b","product/index.html":"9d50a5b86ec55f6389b74c8807eed94c43191f5c","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"0bb9e6c4e5f9b32b6a7323fbec857dc9928b7448"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
(async()=>{
 const liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200,p);assert.equal(l.status,200,p);assert.equal(git(a.body),v,p);liveAssets[p]=git(l.body);if(p.endsWith('.js'))new(require('node:vm').Script)(a.body.toString())}
 const html=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(html.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));
 const defs=[
 ['hospital','cms-qcor-cah','ee1bbc91c01ead95af58838a1d6c4733fdbd0aff5e91e5662441618cd8a3dd38','222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a','cah-regulatory', '2026-11-12'],
 ['home-health','cms-qcor-hha-factual','5f9b09fa60bec68d849215a0a2fd01cb89893220a4664b1e483079fa03cb2243','3b244338ff11e39258aa0620a4b3a6f1813c6b8569f0290380f06493e0344d3d','hha-regulatory','2026-10-21'],
 ['hospice','cms-qcor-hospice','2c68f65cd425f22763d4ac5c652e702a12869124d00ca57058ac480e1dd895d3','3e1cf8b371d40e78ad387a76da5487115c455279087b7672a21bfdc3847b1bb4','hospice-regulatory','2026-11-20']
 ];
 function dt(s){return /^\d{4}-\d{2}-\d{2}$/.test(s??'')&&Date.parse(s)===Date.parse(new Date(s).toISOString().slice(0,10))}
 const fixtures=await Promise.all(defs.map(async([kind,pin,pinSha,dirSha,view,release])=>{
  const [m,dir]=await Promise.all([get('web/'+pin+'/manifest.json',pinSha),get('web/public-directory/'+kind+'.json',dirSha)]),path='web/'+pin+'/shards/TX.json';
  const src=await get(path,m.shards.TX.sha256),by=new Map();
  const dirs=new Map(dir.records.filter(r=>r.state==='TX').map(r=>[r.ccn,r]));
  for(const x of src.rows){
   let ccn,event,date,reporter;
   if(kind==='hospital'){if(!(x[5]==='qualified_postal_code'&&x[12]==='one_exact_ccn_state_candidate'&&x[13]==='TX'))continue;[,ccn,event,date]=x}
   else{
    if(x[11]!=='qualified')continue;
    if(kind==='hospice'){
     if(x[28]!==true||x[5]!=='documented_same_state'||x[12]!=='prior_qualified'||x[27]!=='hospice_directory_candidate'||!({ 'State Agency':'posted_state_agency_factual_review_candidate',ACHC:'posted_ao_factual_review_candidate',TJC:'posted_ao_factual_review_candidate' }[x[6]]===x[26]))continue;
    }else if(x[27]!==true||!['posted_ao_hha_factual_review_candidate','posted_sa_factual_review_candidate'].includes(x[25])||!/^(state agency|sa|chap|tjc|achc)$/i.test(x[6]))continue;
    ccn=x[4];event=x[10];date=x[9];reporter=x[6];
   }
   if(!dirs.has(ccn)||!dt(date)||!event)continue;
   if(kind==='hospital'?(!/^[A-Z0-9]{6}$/.test(event)||date<'2010-01-04'||date>'2026-09-10'):(!/^[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*$/.test(event)||event.length>64))continue;
   if(kind==='hospice'&&(date<'2021-10-01'||date>'2026-09-30'||reporter!=='State Agency'&&date<'2022-10-01'))continue;
   if(!by.has(ccn))by.set(ccn,new Map());
   by.get(ccn).set([date,event,reporter??''].join('|'),{state:'TX',ccn,event,date,...(reporter?{reporter}:{}),edition:src.source_sha256});
  }
  const choices=[...by].sort((a,b)=>b[1].size-a[1].size||a[0].localeCompare(b[0]));
  const [ccn,k]=choices[0], row=dirs.get(ccn);assert(k.size>1);
  const groups=[...k.values()].sort((a,b)=>b.date.localeCompare(a.date)||a.event.localeCompare(b.event)||(a.reporter??'').localeCompare(b.reporter??''));
  return {record:{source:kind,state:'TX',ccn,name:row.name,release},path,view,groups,id:m.source.source_id,edition:src.source_sha256,sourceRows:src.rows.length};
 }));
 const nursing=await get('web/public-directory/nursing.json','36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce');
 const nr=nursing.records.find(r=>r.state==='TX');
 fixtures.push({record:{source:'nursing',state:nr.state,ccn:nr.ccn,name:nr.name,release:'2026-10-28'},groups:[]});
 const target=fixtures[0].groups.find((g,i,a)=>i&&g.date===a[i-1].date)?.date??fixtures[0].groups[0].date;
 const selection={records:fixtures.map(f=>[f.record.source,f.record.state,f.record.ccn].join(':')).join('|'),survey_review:1};
 const route=(x,params,utm='')=>base+'product/'+utm+'#'+x+'?'+new URLSearchParams(params);
 const entry=base+'product/?utm_campaign=qa#compare?'+new URLSearchParams(selection);
 const win=(a,b)=>route('compare',{...selection,survey_from:a,survey_to:b},'?utm_campaign=qa');
 const expected=(a,b,fail='')=>fixtures.flatMap(f=>{
  const groups=f.groups.filter(q=>a<=q.date&&q.date<=b),blocked=fail&&f.path===fail;
  const status=blocked?'source_unavailable':!f.id?'not_applicable':groups.length?'qualified':'no_qualified_group_in_range';
  const prefix=[f.record.source,f.record.ccn,f.record.state,f.id||'',f.edition||'',a,b,status,blocked||!f.id?'':String(groups.length)];
  return !blocked&&groups.length?groups.map(q=>[...prefix,q.date,q.event,q.reporter??'',route(f.view,q)]):[[...prefix,'','','','']];
 });
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 try{
 const widths=[],old=[],controls=[];
 async function open(w,fail=''){
  const ctx=await browser.newContext({viewport:{width:w,height:900},acceptDownloads:true,serviceWorkers:'block'}),errors=[],requests=[];
  await ctx.addInitScript(records=>localStorage.setItem('facilitysignal.public.portfolio.v1',JSON.stringify(records)),fixtures.map(f=>f.record));
  await ctx.route('**/*',async r=>{try{const t=new URL(r.request().url()),p=t.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(t.origin!=='http://localhost:8120')return await r.abort();
    requests.push(p);if(p===fail)return r.fulfill({status:503,body:'temporary outage'});
    const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+t.search):{status:404,body:Buffer.from('')};
    await r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
   }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}});
  const p=await ctx.newPage();p.setDefaultTimeout(22000);p.on('pageerror',e=>errors.push(e.message));return {ctx,p,errors,requests};
 }
 async function csv(p,label){const evt=p.waitForEvent('download');await p.getByRole('button',{name:label}).click();const d=await evt,stream=await d.createReadStream(),buf=[];for await(const x of stream)buf.push(x);return parse(Buffer.concat(buf).toString('utf8').replace(/^\uFEFF/,''))}
 const panel=p=>p.locator('#saved-survey-window[data-ready="true"]'), bounds=['2021-01-01','2026-12-31'];
 const baseline=p=>p.locator('#saved-survey-comparison[data-ready="true"]');
 async function check(p,from,to,fail=''){
  await panel(p).waitFor();
  const [header,...actual]=await csv(p,'Export survey groups in this date range');
  assert.equal(header[12],'exact_evidence_url');assert.equal(header[8],'retained_exact_groups_in_range');assert.deepEqual(actual,expected(from,to,fail));
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  return actual.length;
 }
 for(const w of [360,390,640,768,1024,1440,1920]){
  let {ctx,p,errors}=await open(w);await p.goto(entry);await baseline(p).waitFor();
  if(w===390||w===1440){const [h,...rows]=await csv(p,'Export historical survey comparison');assert.equal(h.length,11);assert(rows.some(r=>r[5]==='not_applicable'));old.push(w)}
  await p.getByLabel('First reported date').fill(bounds[0]);await p.getByLabel('Last reported date').fill(bounds[1]);await p.getByRole('button',{name:'Apply date range'}).click();
  const all=await check(p,...bounds);
  if(w===390||w===1440){
   const exact=panel(p).getByRole('link',{name:new RegExp(fixtures[0].groups[0].event)}).first();const href=await exact.getAttribute('href');await exact.click();await p.waitForURL(u=>u.hash===href);await p.locator('#content[data-ready="cah-regulatory"]').waitFor();assert((await p.locator('#content').innerText()).includes(fixtures[0].groups[0].event));
   await p.goBack();await panel(p).waitFor();const box=await p.locator('input[name="survey_from"]').boundingBox();assert(box&&box.x>=0&&box.x+box.width<=w+1);
   await p.locator('input[name="survey_from"]').scrollIntoViewIfNeeded();console.log('SCREEN'+w+' '+(await p.screenshot({type:'jpeg',quality:35,clip:{x:0,y:0,width:w,height:510}})).toString('base64'));
  }
  await p.goto(win(target,target));const one=await check(p,target,target);
  await p.getByRole('link',{name:'Clear date range'}).click();await baseline(p).waitFor();assert.deepEqual(errors,[]);widths.push({w,all,one});await ctx.close()
 }
 const {ctx,p,errors,requests}=await open(390,fixtures[1].path);
 await p.goto(win(...bounds));await check(p,...bounds,fixtures[1].path);controls.push('isolated-503-no-zero');
 for(const invalid of [win('2025-02-29','2025-03-01'),win('2025-03-02','2025-03-01'),win('',bounds[1]),win(...bounds)+'&survey_from=2022-01-01']){
  requests.length=0;await p.goto(invalid);await p.getByText('The requested date range is invalid', {exact:false}).waitFor();assert(!requests.some(v=>v.includes('cms-qcor-')));assert.equal(await p.locator('#saved-survey-window,#saved-survey-comparison').count(),0)
 }
 controls.push('invalid-missing-reversed-duplicate-no-fallback');
 await p.goto(win('1901-01-01','1901-01-01'));await check(p,'1901-01-01','1901-01-01',fixtures[1].path);
 controls.push('verified-empty-not-zero-findings');assert.deepEqual(errors,[]);await ctx.close();
 console.log('RESULT '+JSON.stringify({runtime:ref,liveAssets,widths,old,controls,target,fixtures:fixtures.map(x=>[x.record.source,x.record.ccn,x.sourceRows??null,x.groups.length,x.edition??null])}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
