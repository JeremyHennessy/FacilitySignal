
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="08c8417699b22611901b8ebedf170de19d5803c5",pins={"product/client.css":"c97ed5667c5fea79f106af4e340b4993eef1b10b","product/index.html":"5f815cc6c8bf47eec0d6d77d2001d04588571fe0","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"4347972a068c339c670daa36fffca1f7e46a92df"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
(async()=>{
 const liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200,p);assert.equal(l.status,200,p);assert.equal(git(a.body),v,p);liveAssets[p]=git(l.body);if(p.endsWith('.js'))new(require('node:vm').Script)(a.body.toString())}
 const ht=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(ht.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));
 const [md,nd,hd]=await Promise.all([get('web/cms-qcor-hospice/manifest.json','2c68f65cd425f22763d4ac5c652e702a12869124d00ca57058ac480e1dd895d3'),
 get('web/cms-snf-expenses/statement.json','f3d7547a84713553d25f863c07eb4e00ac8561d8e84a69b83c1762794ca4ffc7'),
 get('web/hcris-capacity/snf.json','fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f')]);
 const range=['2026-06-19','2026-08-20'];
 const hospice=[['CA','A01735'],['TX','971593']],nursing=[['WI','525313','1424720'],['WI','525522','1426542']];
 const want=[];for(const [st,ccn] of hospice){
  const sh=await get('web/cms-qcor-hospice/shards/'+st+'.json',md.shards[st].sha256);
  const refs=new Map();for(const x of sh.rows){
   if(x[1]!==st||x[4]!==ccn||x[28]!==true||x[9]<range[0]||x[9]>range[1]||x[11]!=='qualified'||x[12]!=='prior_qualified'||x[5]!=='documented_same_state'||x[27]!=='hospice_directory_candidate'||!['State Agency','ACHC','TJC'].includes(x[6]))continue;
   if(!/^[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*$/.test(x[10]))continue;
   const k=[x[9],x[10],x[6]], params={state:st,ccn,event:x[10],date:x[9],reporter:x[6],edition:sh.source_sha256};
   refs.set(k.join('|'),{edition:sh.source_sha256,rank:k,params});
  }
  const ordered=[...refs.values()].sort((a,b)=>b.rank[0].localeCompare(a.rank[0])||a.rank[1].localeCompare(b.rank[1])||a.rank[2].localeCompare(b.rank[2]));assert(ordered.length);
  for(const x of ordered)want.push([ccn,st,x.edition,...x.rank,base+'product/#hospice-regulatory?'+new URLSearchParams(x.params)]);
 }
 for(const [st,ccn,k] of nursing){
  const x=hd.records.find(r=>r.report_key===k),y=nd.records.find(([i])=>i[0]===k);
  assert.deepEqual([x.state,x.ccn,x.period_begin,x.period_end],[st,ccn,'2024-01-01','2024-12-31']);assert.deepEqual(y[0],[k,ccn,st,x.period_begin,x.period_end]);assert.equal(y[1][1],114);assert(!(y[2]&2));
 }
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 const results=[];
 async function selectFacility(p,source,st,ccn){
  await p.locator('#primary a[href="#directory"]').click();
  await p.locator('.search-form select[name=source]').selectOption(source);await p.locator('.search-form select[name=state]').selectOption(st);
  await p.locator('.search-form input[name=q]').fill(ccn);await p.locator('.search-form').getByRole('button',{name:'Search',exact:true}).click();
  await p.waitForURL(u=>u.hash.includes('q='+ccn)&&u.hash.includes('source='+source));
  const res=p.locator('a[href^="#facility?"]').filter({hasText:/./});
  const id=res.and(p.locator('a[href*="ccn='+ccn+'"]'));await id.first().waitFor();assert.equal(await id.count(),1);
  await id.click();await p.locator('#content[data-ready="facility"]').waitFor();assert((await p.locator('.dossier-header').innerText()).includes(st+' / '+ccn));
  await p.getByRole('button',{name:'Save to portfolio',exact:true}).click();await p.getByText('Record saved.',{exact:true}).waitFor();
 }
 async function download(p,label){const evt=p.waitForEvent('download');await p.getByRole('button',{name:label,exact:true}).click();const d=await evt,stream=await d.createReadStream(),buf=[];for await(const b of stream)buf.push(b);return parse(Buffer.concat(buf).toString('utf8').replace(/^\uFEFF/,''))}
 const widthSet=[360,390,640,768,1024,1440,1920];
 try{
 for(const width of widthSet){
  const ctx=await browser.newContext({viewport:{width,height:900},serviceWorkers:'block',acceptDownloads:true}),errors=[];
  await ctx.route('**/*',async r=>{try{const t=new URL(r.request().url()),p=t.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(t.origin!=='http://localhost:8120')return await r.abort();
   const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+t.search):{status:404,body:Buffer.from('')};
   await r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
  }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}});
  const p=await ctx.newPage();p.on('pageerror',e=>errors.push(e.message));p.setDefaultTimeout(45000);
  await p.goto(base+'product/?utm_campaign=workflow#home');
  for(const [st,ccn] of hospice){
   await selectFacility(p,'hospice',st,ccn);await p.locator('#hospice-dossier-summary[data-state="qualified"]').waitFor();
   if(ccn==='A01735'&&[390,1440].includes(width)){
    const open=p.locator('#hospice-dossier-summary li a').first();const target=await open.getAttribute('href');await open.click();await p.waitForURL(u=>u.hash===target);await p.locator('#content[data-ready="hospice-regulatory"]').waitFor();await p.goBack();await p.locator('#hospice-dossier-summary[data-state="qualified"]').waitFor()
   }
  }
  await p.locator('#primary a[href="#portfolio"]').click();
  const fields=p.locator('#portfolio-list tbody input[type=checkbox]');await fields.first().waitFor();assert.equal(await fields.count(),2);
  for(const [,ccn] of hospice)await p.locator('#portfolio-list tbody tr').filter({has:p.locator('a[href*="ccn='+ccn+'"]')}).getByRole('checkbox').check();
  await p.getByRole('button',{name:'Compare selected',exact:true}).click();
  await p.getByRole('link',{name:'Compare historical survey evidence',exact:true}).click();
  await p.getByLabel('First reported date').fill(range[0]);await p.getByLabel('Last reported date').fill(range[1]);await p.getByRole('button',{name:'Apply date range',exact:true}).click();
  await p.locator('#saved-survey-window[data-ready="true"]').waitFor();
  const [hc,...body]=await download(p,'Export survey groups in this date range');
  const col=k=>hc.indexOf(k);
  assert.deepEqual(body.map(x=>['directory_ccn','reported_state','survey_source_sha256','reported_survey_date','survey_event','reported_authority','exact_evidence_url'].map(k=>x[col(k)])),want);
  await p.getByRole('link',{name:'Back to saved-record comparison',exact:true}).click();await p.getByRole('link',{name:'Back to portfolio',exact:true}).click();
  await p.locator('#portfolio-list').waitFor();assert.equal(await p.locator('#portfolio-list input[type=checkbox]:checked').count(),2);
  for(const [st,ccn] of nursing)await selectFacility(p,'nursing',st,ccn);
  await p.locator('#primary a[href="#portfolio"]').click();await p.locator('#portfolio-list').waitFor();
  await p.locator('#portfolio-list select[name=source]').selectOption('nursing');await p.locator('#portfolio-list select[name=state]').selectOption('WI');
  await p.getByRole('button',{name:'Filter portfolio',exact:true}).click();
  await p.locator('#portfolio-list').waitFor();await p.getByRole('link',{name:'Investigate portfolio evidence',exact:true}).click();
  await p.getByRole('link',{name:'Check saved providers for historical reports',exact:true}).click();
  const gp=p.locator('#portfolio-fiscal-pairs select');await gp.waitFor();const vv=await gp.locator('option').evaluateAll(o=>o.map(x=>x.value));
  assert(vv.includes('nursing|2024-01-01|2024-12-31'));await gp.selectOption('nursing|2024-01-01|2024-12-31');
  for(const [,,id] of nursing)await p.locator('#portfolio-fiscal-selection').getByRole('checkbox',{name:new RegExp('report '+id+'$')}).check();
  await p.locator('#portfolio-fiscal-selection').getByRole('button',{name:'Open shareable fiscal comparison',exact:true}).click();
  await p.waitForURL(u=>u.hash.startsWith('#fiscal-evidence?'));await p.locator('#content[data-ready="fiscal-evidence"],#content[data-ready="error"]').waitFor();
  assert(!await p.locator('#content[data-ready="error"]').count(),await p.locator('#content').innerText());
  await p.locator('select[name=fiscal_brief_measure]').selectOption('equipment');
  await p.locator('#public-fiscal-measure-differences').waitFor();const [fc,row]=await download(p,'Export reported amount differences');
  for(const [col,val] of Object.entries({measure_id:'equipment',reference_report_key:'1424720',reference_amount_usd:'114',peer_report_key:'1426542',peer_amount_usd:'114',peer_minus_reference_usd:'0',calculation_status:'calculated'}))assert.equal(row[fc.indexOf(col)],val);
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);
  results.push({width,surveyGroups:body.length,amountDelta:row[fc.indexOf('peer_minus_reference_usd')]});await ctx.close()
 }
 console.log('RESULT '+JSON.stringify({runtime:ref,liveAssets,results,hospice,nursing,want}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
