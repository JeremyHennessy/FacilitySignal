
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="3ffe0e57f2e23cfd93afae89769ef9acbbfa3d81", pins={"product/index.html":"75d4dc0df53db2b55a6b0c29e11d833c739428bd","product/product.js":"f37e104b4ff7f07fda6e6f6ed6ff74cc05ea7403","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const em='web/cms-qcor-emtala/', manifestSha='3f031da1b74a89b68b8c234f8833fe80f9010e4ed21cc60d96f2288778757713';
const cached=new Map(), file=(u)=>{if(!cached.has(u))cached.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cached.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}

const unitSha="97a5e6da96249b2d24b0ef7f1ab5de983b84a896", productSha="09e0f01c3f5be5497cdc2f542d096e9733be63e6d193cd49a9745c8eb9eded4b";

(async()=>{
 const asset={};
 for(const [p,h] of Object.entries(pins)){const f=await file(raw+p);assert.equal(f.status,200,p);assert.equal(git(f.body),h,p);asset[p]=sha(f.body)}
 assert.equal(asset['product/product.js'],productSha);
 const unit=await file(raw+'scripts/verify_public_fiscal_peer_anchor_20261220.mjs');assert.equal(git(unit.body),unitSha);
 const js=(await file(raw+'product/product.js')).body.toString('utf8'), html=(await file(raw+'product/index.html')).body.toString('utf8');assert(html.includes('product.js?v='+productSha.slice(0,16)));
 new Function(js);
 const unitBody=unit.body.toString('utf8').split('\n').filter(x=>!x.startsWith('import ')&&!x.startsWith('const full=')).join('\n');
 new Function('full','assert','vm','console',unitBody)(js,assert,require('node:vm'),console);
 const cases=[
 {source:'hospital',state:'AZ',ccn:'030030',report:'817892',other:'030094',otherReport:'817798',period:'2024-04-01/2025-03-31'},
 {source:'nursing',state:'AZ',ccn:'035070',report:'1421179',other:'035083',otherReport:'1421187',period:'2024-01-01/2024-12-31'}
 ];
 for(const x of cases){
   const data=await file(live+'web/public-directory/'+x.source+'.json'); assert.equal(data.status,200);
   const record=JSON.parse(data.body).records.find(r=>r.ccn===x.other&&r.state===x.state); assert(record&&record.name); x.name=record.name;
 }
 const launcher={headless:true,chromiumSandbox:true,...(process.env.BROWSER_EXECUTABLE ? {executablePath:process.env.BROWSER_EXECUTABLE} : {})};
 const b=await chromium.launch(launcher);const visits=[];
 try{
 for(const width of [390,768,1024,1440,1920,2560,3440]){
 const ctx=await b.newContext({viewport:{width,height:900},acceptDownloads:true});
 try{
  const page=await ctx.newPage(),bad=[],errors=[];page.on('pageerror',e=>errors.push(String(e)));
  await ctx.route('**/*',async route=>{const u=new URL(route.request().url()); const p=u.pathname.replace(/^\/FacilitySignal\//,'').replace(/^product\/$/,'product/index.html');
   if(u.origin!=='http://localhost:8120'||!u.pathname.startsWith('/FacilitySignal/')||(!pins[p]&&!p.startsWith('web/'))){await route.abort();return}
   try{const f=await file((pins[p]?raw:live)+p);if(f.status!==200)bad.push([p,f.status]);await route.fulfill({status:f.status,body:f.body,contentType:p.endsWith('.js')?'application/javascript':p.endsWith('.css')?'text/css':p.endsWith('.json')?'application/json':'text/html'});}
   catch(err){bad.push([p,String(err)]);await route.abort()}
  });
  const start=base+'product/?utm_source=exact_peer_qa';
  const ready=async id=>{try{await page.locator('main[data-ready="'+id+'"]').waitFor({state:'visible',timeout:26000});}catch(e){throw Error(id+' '+(await page.locator('main').innerText()).slice(0,600)+' '+JSON.stringify(bad)+' '+e)}};
  const link=(name)=>page.getByRole('link',{name,exact:true});
  const button=(name)=>page.locator('main').getByRole('button',{name,exact:true});
  const storage=()=>page.evaluate(()=>localStorage.getItem('facilitysignal.public.portfolio.v1'));
  const select=(report)=>page.getByRole('checkbox',{name:new RegExp(' report '+report+'$')});
  for(const x of cases){
   const exact='#historical-report?'+new URLSearchParams({source:x.source,state:x.state,ccn:x.ccn,report:x.report});
   await page.goto(start+exact);await ready('historical-report');
   assert.equal(await page.locator('main').getByRole('heading',{name:'Historical cost report '+x.report,exact:true}).count(),1);
   const prior=await storage();
   const peer=link('Compare this report with peers'), anchorHref=await peer.getAttribute('href');
   const sel=new URLSearchParams(anchorHref.split('?')[1]), tuple=x.state+':'+x.ccn+':'+x.report;
   assert.equal(sel.get('peer'),tuple);assert.equal(sel.get('period'),x.period);
   await peer.click();await ready('historical-reports');
   assert((await page.locator('main').innerText()).includes('report '+x.report+'. The pinned report stays selected across pages.'));
   assert(await page.locator('main select[name="period"]').isDisabled());
   const compare=button('Open shareable fiscal comparison');assert(await compare.isDisabled());
   if(width===390||width===1440){
     const next=link('Next').first();if(await next.count()){await next.click();await ready('historical-reports');assert.equal(new URLSearchParams(new URL(page.url()).hash.split('?')[1]).get('peer'),tuple);assert(await compare.isDisabled());}
   }
   await page.getByLabel('Provider name',{exact:true}).fill(x.name);
   await button('Search').click();await page.waitForURL(u=>new URLSearchParams(u.hash.split('?')[1]).get('q')===x.name);await select(x.otherReport).waitFor({state:'visible',timeout:26000});await ready('historical-reports');
   assert.equal(new URLSearchParams(new URL(page.url()).hash.split('?')[1]).get('peer'),tuple);
   assert.equal(await select(x.otherReport).count(),1);
   await select(x.otherReport).check();assert(await compare.isEnabled());
   await compare.click();await ready('fiscal-evidence');await page.locator('#public-fiscal-regulatory[data-ready=true]').waitFor();
   const hash=new URL(page.url()).hash, params=new URLSearchParams(hash.split('?')[1]);
   assert.equal(params.get('reports'),tuple+'|'+x.state+':'+x.other+':'+x.otherReport);
   const url=new URL(await page.getByLabel('Exact public comparison link').inputValue());
   assert.equal(url.search,'');assert.equal(url.hash,hash);assert.equal(await storage(),prior);
   const tab=await ctx.newPage();await tab.goto(url.href);
   await tab.locator('#public-fiscal-regulatory[data-ready=true]').waitFor({timeout:26000});assert.equal(await tab.locator('#public-fiscal-exact-reports tbody tr').count(),2);await tab.close();
   await page.goBack();await ready('historical-reports');assert.equal(await select(x.otherReport).isChecked(),false);
   await link('Clear pinned report').click();await page.waitForURL(u=>!new URLSearchParams(u.hash.split('?')[1]).has('peer'));await link('Clear pinned report').waitFor({state:'detached',timeout:26000});await ready('historical-reports');assert.equal(new URLSearchParams(new URL(page.url()).hash.split('?')[1]).has('peer'),false);
   assert.equal(await page.locator('main select[name="period"]').isDisabled(),false);
   if(width===390||width===1440){
    await page.goto(start+anchorHref+'&peer='+encodeURIComponent(tuple));await ready('error');assert((await page.locator('main').innerText()).includes('Invalid exact comparison anchor'));
    await page.goto(start+anchorHref.replace(encodeURIComponent(tuple),encodeURIComponent(x.state+':'+x.ccn+':99999999')));await ready('error');assert((await page.locator('main').innerText()).includes('No different report was substituted'));
   }
   const v={width,source:x.source,report:x.report,peer:x.otherReport,leadingZerosPreserved:true,untaggedSharedURL:true,noPortfolioSideEffect:true,newTabRows:2};visits.push(v);console.log(JSON.stringify(v));
  }
  assert.deepEqual(errors,[]);
 }finally{await ctx.close()}
 }
 console.log(JSON.stringify({complete:true,ref,assets:asset,chrome:b.version(),journeys:visits.length}));
 }finally{await b.close()}
})().catch(e=>{console.error(e.stack);process.exitCode=1});
