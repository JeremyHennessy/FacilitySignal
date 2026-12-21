
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="bbdf5b7b5e152691fc72e88eb6f8196c9fd2736e", pins={"product/index.html":"f147f3d9750e1c810c434a7b7069ca0a33048242","product/product.js":"36a360ba558c6e7b1234f79ee72acd40b78417ca","product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0"};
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
 let journeys=0,negative=0,roundTrips=0;
 try{
 for(const width of [390,768,1024,1440,1920,2560,3440])for(const f of fixtures){
  const ctx=await browser.newContext({viewport:{width,height:900},acceptDownloads:true});
  let unavailable=false;
  try{
   const page=await ctx.newPage(),errs=[];page.on('pageerror',e=>errs.push(e.message));
   await ctx.route('**/*',async r=>{
    const u=new URL(r.request().url()),p=u.pathname.replace(/^\/FacilitySignal\//,'').replace(/^product\/$/,'product/index.html');
    if(u.origin!=='http://localhost:8120'||!u.pathname.startsWith('/FacilitySignal/')||(!pins[p]&&!p.startsWith('web/')))return r.abort();
    try{const a=unavailable&&p===f.path?{status:503,body:Buffer.from('Temporary source unavailable')}:await file((pins[p]?raw:live)+p);await r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':p.endsWith('.json')?'application/json':'text/html'});}catch{return r.abort();}
   });
   const from=(extra={})=>base+'product/?utm_source=portable_qa#nursing-finding?'+new URLSearchParams({state:f.state,ccn:f.ccn,family:f.family,edition:mf.release,position:f.position,pack,q:'drop this visit filter',...extra});
   const ready=(view='nursing-finding')=>page.locator('main[data-ready="'+view+'"]').waitFor({timeout:22000});
   const exportCsv=async name=>{const ev=page.waitForEvent('download');await page.getByRole('button',{name,exact:true}).click();return parse(require('node:fs').readFileSync(await (await ev).path(),'utf8'));};
   function href(link,pos,comparison=0){
    const u=stamp(link),[view,query]=u.hash.split('?'), keys=Object.fromEntries(new URLSearchParams(query));
    same(u.origin,'http://localhost:8120');same(u.pathname,'/FacilitySignal/product/');same(u.search,'');same(view,'#nursing-finding');
    assert.deepEqual(keys,{state:f.state,ccn:f.ccn,family:f.family,edition:mf.release,pack,position:String(pos),saved_tag:f.tag,...(comparison?{related_page:'1',compare_position:String(comparison)}:{})});
    return u;
   }
   await page.goto(from({related_page:'1',compare_position:f.second}));await ready();
   const single=await exportCsv('Export exact finding'), combo=await exportCsv('Export two-row comparison');
   same(single.length,2);same(combo.length,11);assert.deepEqual(single[1].slice(8,-1),f.row.map(x=>String(x??'')));
   const v=fields(combo);same(v.field.length,10);assert.deepEqual(v.selected_retained_value,f.row.map(x=>String(x??'')));assert.deepEqual(v.compared_retained_value,f.peer.map(x=>String(x??'')));
   const first=href(single[1].at(-1),f.position);
   for(let i=0;i<10;i++){
    same(v.selected_exact_finding_url[i],first.href);
    href(v.compared_exact_finding_url[i],f.second);href(v.exact_comparison_url[i],f.position,f.second);
   }
   for(const h of ['#nursing-finding-comparison','#nursing-finding-record'])assert(await page.locator(h).isVisible());
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
   journeys++;
   if(width===390||width===1440){
    const compare=href(v.exact_comparison_url[0],f.position,f.second);
    await page.goto(compare.href);await ready();assert.match(await page.locator('#nursing-finding-comparison').innerText(),new RegExp('Compared row '+f.second));
    const peer=href(v.compared_exact_finding_url[0],f.second);await page.goto(peer.href);await ready();same((await exportCsv('Export exact finding'))[1][6],String(f.second));
    await page.goBack();await ready();assert(await page.locator('#nursing-finding-comparison').isVisible());roundTrips++;
    await page.goto(first.href+'&position='+f.second);await ready('error');assert.match(await page.locator('main').innerText(),/ambiguous exact/);negative++;
    const bad=new URL(first);const [view,q]=bad.hash.split('?');const args=new URLSearchParams(q);args.set('saved_tag',f.tag==='F9999'?'F9998':'F9999');bad.hash=view+'?'+args;
    await page.goto(bad.href);await ready('error');assert.match(await page.locator('main').innerText(),/tag no longer matches/);negative++;
    unavailable=true;await page.goto(first.href);await page.reload();await ready('error');assert.equal(await page.getByRole('button',{name:'Export exact finding'}).count(),0);negative++;
   }
   same(errs.length,0);
  }finally{await ctx.close()}
 }
 }finally{await browser.close()}
 console.log(JSON.stringify({runtime:ref,assets,pins,liveAssets,publicManifest:pack,fixtures:fixtures.map(({row,peer,...a})=>({...a,dates:[row[0],peer[0]]})),journeys,roundTrips,negative}));
})().catch(e=>{console.error(e);process.exitCode=1});
