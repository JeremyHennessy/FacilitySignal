const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const A=require('node:assert/strict'), fs=require('node:fs'),{createHash}=require('node:crypto');
const ref="4c59c3ab41c775289694a96ffb1c6c8578f0a909", pins={"product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d","product/index.html":"9a1519a1905e960a4acb3abc0190d0b1df2b5591","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"1c5417928a76214727bf7ad98d25fa9ee02eee9e"}, assetJs="2cadad4bb532cb3e144a625518a2a079b4a81943211bf3514869b184991f0bb5",assetHtml="7926dbcd9d640f46f22c1539f1c21a7c3f215cd83e04cc67b6c58c754b652a93";
const root='http://localhost:8120/FacilitySignal/', publicRoot='https://jeremyhennessy.github.io/FacilitySignal/', code='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/';
const pub='web/hcris-capacity/snf.json',ap='web/nursing-chain-evidence.json';
const dig=(b,a='sha256')=>createHash(a).update(b).digest('hex');
const blob=b=>dig(Buffer.concat([Buffer.from('blob '+b.length+'\0'),b]),'sha1');
const cache=new Map();function get(url){if(!cache.has(url))cache.set(url,(async()=>{const r=await fetch(url,{signal:AbortSignal.timeout(22000)});return {status:r.status,b:Buffer.from(await r.arrayBuffer())};})());return cache.get(url)}
async function pinned(path,h){const o=await get(publicRoot+path);A.equal(o.status,200);A.equal(dig(o.b),h,path);return JSON.parse(o.b);}
const period='2024-01-01/2024-12-31',state='AZ',gid='507';
const path=(id,st,period='')=>'#organizations?'+new URLSearchParams({id,state:st,historical:'1',...(period?{orgperiod:period}:{})});
const memberKey=x=>x.state+':'+x.ccn, reportRef=x=>memberKey(x)+':'+x.report_key;
const fiscalPin="fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f";
const fiscalEdition=fiscalPin+".f3d7547a84713553d25f863c07eb4e00ac8561d8e84a69b83c1762794ca4ffc7";
(async()=>{
 const [aff,hcris]=await Promise.all([pinned(ap,'93c9c581f78511e79a22255524c14f2b34a62545598a8633eea6bb6efab22322'),pinned(pub,fiscalPin)]);
 const map=new Map(aff.members.map(([c,s,id])=>[s+':'+c,id]));
 const by=new Map(hcris.records.filter(x=>x.period_begin+'/'+x.period_end===period).map(x=>[x.report_key,x]));
 const cohorts=new Map();
 for(const x of by.values()){
  const g=map.get(memberKey(x));if(g==null||x.state!=='AZ')continue;
  const k=x.state+':'+g,v=cohorts.get(k)||[];v.push(x);cohorts.set(k,v);
 }
 const expected=cohorts.get(state+':'+gid);
 const [small,one]=[...cohorts].find(([k,v])=>v.length===1&&k!==state+':'+gid);
 A(expected.length>=6);A.equal(one.length,1);
 const assets={};
 for(const [p,h] of Object.entries(pins)){const x=await get(code+p);A.equal(x.status,200);A.equal(blob(x.b),h);assets[p]=dig(x.b);}
 A.equal(assets['product/product.js'],assetJs);A.equal(assets['product/index.html'],assetHtml);
 const html=(await get(code+'product/index.html')).b.toString();
 for(const p of ['client.css','product.css','product.js'])A(html.includes(p+'?v='+assets['product/'+p].slice(0,16)));
 const b=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE,chromiumSandbox:true,headless:true}), summaries=[];
 try{for(const width of [390,768,1024,1440,1920,2560,3440]){
  const ctx=await b.newContext({viewport:{width,height:940},acceptDownloads:true,serviceWorkers:'block'});
  try{
   const page=await ctx.newPage(),fail=[],errors=[];let forced=null;
   page.on('pageerror',e=>errors.push(String(e)));
   await ctx.route('**/*',async rt=>{
    const u=new URL(rt.request().url()), p=u.pathname.replace(/^\/FacilitySignal\//,'').replace(/^product\/$/,'product/index.html');
    if(u.origin!=='http://localhost:8120'||!u.pathname.startsWith('/FacilitySignal/')||(!pins[p]&&!p.startsWith('web/'))){await rt.abort();return;}
    try{
     if(p===forced){await rt.fulfill({status:503,body:'controlled public source unavailability'});return;}
     const x=await get((pins[p]?code:publicRoot)+p);
     if(x.status!==200)fail.push([p,x.status]);
     await rt.fulfill({status:x.status,body:x.b,contentType:p.endsWith('.js')?'application/javascript':p.endsWith('.css')?'text/css':p.endsWith('.json')?'application/json':'text/html'});
    }catch(e){fail.push([p,String(e)]);await rt.abort();}
   });
   const go=h=>page.goto(root+'product/?utm_campaign=candidate_org'+h);
   const dom=page.locator('#organization-historical-report'), ok=()=>page.locator('#organization-historical-report[data-ready=true]').waitFor({timeout:24000});
   const rows=dom.locator('#organization-historical-reports tbody tr'), choose=dom.locator('#organization-fiscal-comparison'), btn=choose.getByRole('button',{name:'Open shareable fiscal comparison',exact:true});
   await go(path(gid,state));await ok();A.equal(await choose.count(),0);A.equal(await rows.getByRole('checkbox').count(),0);
   A.match(await dom.locator('#organization-fiscal-comparison-unavailable').innerText(),/Choose an exact fiscal period/);
   await dom.locator('select[name=orgperiod]').selectOption(period);
   const orgHash=path(gid,state,period);await page.waitForURL(u=>u.hash===orgHash);await ok();await btn.waitFor();
   const selectedPage=await rows.count();A(selectedPage>=6&&selectedPage<=25);
   const ids=[];
   for(const row of await rows.all()){
    const cells=await row.locator('td').allTextContents(), id=cells[1], fact=by.get(id);
    A(fact&&expected.some(x=>x.report_key===id));A.equal(cells[2],'2024-01-01 to 2024-12-31');
    A.equal(await row.getByRole('checkbox').count(),1);ids.push(fact);
   }
   // Existing source export still carries the whole selected cohort, not the visible-page comparison selection.
   if(width===390||width===1440){
    const download=page.waitForEvent('download',{timeout:15000});
    await dom.getByRole('button',{name:'Export historical member evidence (CSV)',exact:true}).click();
    const data=fs.readFileSync(await (await download).path(),'utf8');A.match(data,/"report_key","period_begin","period_end"/);A(!data.split('\n')[0].includes('Compare'));
    for(const x of expected)A(data.includes('"'+x.report_key+'","'+x.period_begin+'","'+x.period_end+'"'),x.report_key);
   }
   const controls=rows.getByRole('checkbox');
   A(await btn.isDisabled());await controls.nth(0).check();A(await btn.isDisabled());
   await controls.nth(1).check();A(await btn.isEnabled());
   for(let j=2;j<=4;j++)await controls.nth(j).check();
   A(await btn.isDisabled());await controls.nth(4).uncheck();A(await btn.isEnabled());
   await controls.nth(3).uncheck();await controls.nth(2).uncheck();
   const comparison='#fiscal-evidence?'+new URLSearchParams({source:'nursing',edition:fiscalEdition,reports:ids.slice(0,2).map(reportRef).join('|')});
   await btn.focus();await btn.press('Enter');await page.waitForURL(u=>u.hash===comparison);
   const exact=page.locator('#public-fiscal-exact-reports tbody tr');await exact.first().waitFor();A.equal(await exact.count(),2);
   const share=new URL(await page.getByLabel('Exact public comparison link').inputValue());A.equal(share.search,'');A.equal(share.hash,comparison);
   const link=page.locator('#public-fiscal-organizations').getByRole('link',{name:/Open same-date member chronology/}).first();
   await link.waitFor({timeout:24000});const q=new URLSearchParams((await link.getAttribute('href')).split('?')[1]);
   A.equal(q.get('id'),gid);A.equal(q.get('state'),state);A.equal(q.get('od_from'),'2024-01-01');A.equal(q.get('od_to'),'2024-12-31');
   await link.click();await page.locator('#organization-regulatory-report[data-ready=true]').waitFor({timeout:24000});
   A.equal(await page.locator('#organization-regulatory-dates input[name="od_from"]').inputValue(),'2024-01-01');
   await page.goBack();await page.waitForURL(u=>u.hash===comparison);await exact.first().waitFor();
   await page.goBack();await page.waitForURL(u=>u.hash===orgHash);await ok();A.equal(await dom.locator('select[name=orgperiod]').inputValue(),period);
   await page.goForward();await page.waitForURL(u=>u.hash===comparison);await exact.first().waitFor();
   A(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
   if(width===390||width===1440){
    const [st,g]=small.split(':');await go(path(g,st,period));await ok();A.equal(await rows.count(),1);A.equal(await btn.count(),0);
    A.match(await dom.locator('#organization-fiscal-comparison-unavailable').innerText(),/At least two exact member reports/);
    await go(path(gid,state,'1900-01-01/1900-12-31'));await page.locator('#organization-historical-report[data-ready=unavailable]').waitFor();A.equal(await btn.count(),0);
    forced=pub;await go(path(gid,state,period));await page.reload();await page.locator('#organization-historical-report[data-ready=error]').waitFor({timeout:22000});A.equal(await btn.count(),0);
    A.equal(await dom.getByRole('button',{name:'Export historical member evidence (CSV)',exact:true}).count(),0);
   }
   A.deepEqual(errors,[]);A.deepEqual(fail,[]);
   const line={width,expectedCohort:expected.length,selectedPage,refs:ids.slice(0,2).map(reportRef),backForward:true,negatives:width===390||width===1440?3:0};
   summaries.push(line);console.log(JSON.stringify(line));
  }finally{await ctx.close();}
 }
 console.log(JSON.stringify({verified:true,ref,widths:summaries.length,assets,chrome:b.version(),small,one:reportRef(one[0])}));
 }finally{await b.close();}
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
