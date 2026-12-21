
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="1b1191973fa1787a659a1f6a326371a277255144", pins={"product/index.html":"5613fcf5ea2ebe44678077d8fc44d4281057faf6","product/product.js":"b1cfc8e6c335a8aa753938f9f88675cfc45c2610","product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const em='web/cms-qcor-emtala/', manifestSha='3f031da1b74a89b68b8c234f8833fe80f9010e4ed21cc60d96f2288778757713';
const cached=new Map(), file=(u)=>{if(!cached.has(u))cached.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cached.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
const pack='509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948',dir='web/cms-nursing-regulatory/';
async function source(path,hash){const b=await file(live+path);assert.equal(b.status,200,path);assert.equal(sha(b.body),hash,path);return JSON.parse(b.body)}
const fields=v=>Object.fromEntries(v[0].map((key,i)=>[key,v.slice(1).map(row=>row[i])]));
const same=(a,b)=>assert.equal(a,b);
const stamp=(v)=>new URL(v);
(async()=>{
 const assets={};const liveAssets={};
 for(const [p,hash] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);same(a.status,200);same(git(a.body),hash);same(l.status,200);liveAssets[p]=git(l.body);assets[p]=sha(a.body)}
 const html=(await file(raw+'product/index.html')).body.toString('utf8');
 for(const p of ['client.css','product.css','product.js'])assert(html.includes(p+'?v='+assets['product/'+p].slice(0,16)));
 const mf=await source(dir+'manifest.json',pack),fixtures=[];
 for(const name of ['health_citations','fire_citations']){
  for(const [state,ccn] of [['AZ','035070'],['VA','495140'],['VA','495096'],['NY','335148']]){
   const key=state+'-'+([...ccn].reduce((s,c)=>s+c.charCodeAt(0),0)%8),path=dir+'shards/'+key+'.json';
   const rec=(await source(path,mf.shards[key].sha256)).records[ccn];if(!rec)continue;
   const rows=rec[name], at=rows.findIndex((a,i)=>/^[A-Z][0-9]{4}$/.test(a[2])&&rows.some((b,j)=>i<j&&a[2]===b[2]&&a[0]!==b[0]));if(at<0)continue;
   const ix=rows.findIndex((b,j)=>at<j&&rows[at][2]===b[2]&&rows[at][0]!==b[0]);
   fixtures.push({state,ccn,family:name,position:at+1,second:ix+1,tag:rows[at][2],row:rows[at],peer:rows[ix],path,pin:mf.shards[key].sha256});break;
  }
 }
 same(fixtures.length,2);

 const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE,chromiumSandbox:true});
 let journeys=0,roundTrips=0,negative=0;
 const key='facilitysignal.public.nursing-evidence.v1', url=base+'product/?utm_source=reading_qa#portfolio?nursing_evidence=1';
 const pointer=(f,compare=0)=>({state:f.state,ccn:f.ccn,family:f.family,edition:mf.release,pack,position:f.position,compare_position:compare,tag:f.tag});
 const fixtureEntries=[pointer(fixtures[0]),pointer(fixtures[1],fixtures[1].second)];
 function locator(f,compare=0){
  return base+'product/#nursing-finding?'+new URLSearchParams({state:f.state,ccn:f.ccn,family:f.family,edition:mf.release,pack,position:f.position,...(compare?{compare_position:compare,related_page:1}:{})});
 }
 function verifyURL(href,f,pos,cmp=0){
  const u=new URL(href),[head,q]=u.hash.split('?');same(u.origin,'http://localhost:8120');same(u.pathname,'/FacilitySignal/product/');same(u.search,'');same(head,'#nursing-finding');
  assert.deepEqual(Object.fromEntries(new URLSearchParams(q)),{state:f.state,ccn:f.ccn,family:f.family,edition:mf.release,pack,position:String(pos),saved_tag:f.tag,...(cmp?{related_page:'1',compare_position:String(cmp)}:{})});return u;
 }
 try{
 for(const width of [390,768,1024,1440,1920,2560,3440]){
  const ctx=await browser.newContext({viewport:{width,height:900},acceptDownloads:true});let fail='';
  try{
   const page=await ctx.newPage(), errors=[];page.on('pageerror',e=>errors.push(e.message));
   await ctx.route('**/*',async r=>{
    const u=new URL(r.request().url()),p=u.pathname.replace(/^\/FacilitySignal\//,'').replace(/^product\/$/,'product/index.html');
    if(u.origin!=='http://localhost:8120'||!u.pathname.startsWith('/FacilitySignal/')||(!pins[p]&&!p.startsWith('web/')))return r.abort();
    try{const a=fail&&p===fail?{status:503,body:Buffer.from('Temporary source unavailable')}:await file((pins[p]?raw:live)+p);await r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':p.endsWith('.json')?'application/json':'text/html'});}catch{return r.abort();}
   });
   const ready=(view='portfolio')=>page.locator('main[data-ready="'+view+'"]').waitFor({timeout:22000});
   const button=()=>page.getByRole('button',{name:'Download checked evidence list CSV',exact:true});
   const exportList=async()=>{
    await button().waitFor({timeout:10000});const event=page.waitForEvent('download',{timeout:16000}).catch(e=>e);await button().click({timeout:10000});const got=await event;if(got instanceof Error)throw Error(width+' '+await page.locator('main').innerText()+' '+JSON.stringify(errors));
    const read=parse(require('node:fs').readFileSync(await got.path(),'utf8')), [columns,...rows]=read;
    return rows.map(row=>Object.fromEntries(columns.map((x,i)=>[x,row[i]])));
   };
   await page.goto(url);await ready();same(await button().count(),0);
   if(width===390||width===1440){
    await page.goto(locator(fixtures[0]));await ready('nursing-finding');await page.getByRole('button',{name:'Save exact finding',exact:true}).click();
    await page.goto(locator(fixtures[1],fixtures[1].second));await ready('nursing-finding');await page.getByRole('button',{name:'Save exact comparison',exact:true}).click();
   }else {await page.evaluate(([key,e])=>localStorage.setItem(key,JSON.stringify(e)),[key,fixtureEntries]);await page.reload();await ready();}
   await page.goto(url);await ready();
   const before=await page.evaluate(key=>localStorage.getItem(key),key);assert.deepEqual(JSON.parse(before),fixtureEntries);
   const rows=await exportList();same(rows.length,2);
   for(const [i,x] of rows.entries()){
    const f=fixtures[i];same(x.verification,'verified');same(x.state,f.state);same(x.ccn,f.ccn);same(x.citation_family,f.family);same(x.saved_tag,f.tag);same(x.selected_survey_date,f.row[0]);same(x.selected_scope_severity,f.row[5]);same(x.pack_manifest_sha256,pack);
    verifyURL(x.selected_exact_finding_url,f,f.position);
    if(i){same(x.compared_survey_date,f.peer[0]);same(x.compared_scope_severity,f.peer[5]);verifyURL(x.compared_exact_finding_url,f,f.second);verifyURL(x.exact_comparison_url,f,f.position,f.second);}
    else for(const k of ['compared_survey_date','compared_scope_severity','compared_exact_finding_url','exact_comparison_url'])same(x[k],'');
   }
   same(await page.evaluate(key=>localStorage.getItem(key),key),before);assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));journeys++;
   if(width===390||width===1440){
    await page.goto(rows[1].exact_comparison_url);await ready('nursing-finding');assert(await page.locator('#nursing-finding-comparison').isVisible());await page.goBack();await ready();assert(await button().isVisible());roundTrips++;
    const mutated=[...fixtureEntries,{...fixtureEntries[0],position:9999999},{...fixtureEntries[0],edition:'2025-01-01'}];
    await page.evaluate(([key,e])=>localStorage.setItem(key,JSON.stringify(e)),[key,mutated]);await page.reload();await ready();
    const mixed=await exportList();assert.deepEqual(mixed.map(r=>r.verification),['verified','verified','identity_mismatch','edition_unavailable']);
    for(const r of mixed.slice(2))for(const k of ['selected_survey_date','selected_exact_finding_url','exact_comparison_url'])same(r[k],'');
    negative+=2;
    fail=fixtures[0].path;await page.reload();await ready();
    const broken=await exportList();same(broken[0].verification,'source_unavailable');same(broken[0].selected_exact_finding_url,'');negative++;
    fail='';await page.evaluate(key=>localStorage.setItem(key,'{'),key);await page.reload();await ready();same(await button().count(),0);same(await page.evaluate(key=>localStorage.getItem(key),key),'{');negative++;
   }
   same(errors.length,0);
  }finally{await ctx.close()}
 }
 }finally{await browser.close()}
 console.log(JSON.stringify({runtime:ref,assets,pins,liveAssets,publicManifest:pack,fixtures:fixtures.map(({row,peer,...a})=>({...a,dates:[row[0],peer[0]]})),journeys,roundTrips,negative}));
})().catch(e=>{console.error(e);process.exitCode=1});
