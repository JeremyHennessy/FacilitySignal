
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="25c90d2b32712da76281051b4c15e0fe6f46c4ba",pins={"product/client.css":"c97ed5667c5fea79f106af4e340b4993eef1b10b","product/index.html":"d392bd0ed91a1e7c92fc58b3407f25c4b2eb4cbb","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"97460411ae54616aa2a46ea28b461f87b851b4d0"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
(async()=>{
 const liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200,p);assert.equal(l.status,200,p);assert.equal(git(a.body),v,p);liveAssets[p]=git(l.body);if(p.endsWith('.js'))new (require('node:vm').Script)(a.body.toString())}
 const ht=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(ht.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));
 const old='2044e2a4d1ee3f8fb16d92f728cde8b181ab28859f40c80e11efae6903bdc6fc',latest='02a8d34a68d6fda12e92fd944c34364440a45d00046897bb6b7f402742427c5b';
 const oldPath='web/institutional-water/evidence.json',curPath='web/nyc-property-refresh/evidence.json';
 const [before,after]=await Promise.all([get(oldPath,old),get(curPath,latest)]);
 const fams=['FS-094','FS-185','FS-186','FS-191','FS-192'], pairIndex=after.columns['FS-182'].indexOf('bin_bbl'), oldSites=new Map(before.sites.map(x=>[x[0],x[pairIndex]]));
 function delta(site){
  const pair=site[pairIndex],out=[];
  for(const f of fams){
   const groups=new Map();
   for(const [idx,rt] of [before,after].entries())for(const row of rt.properties[pair][f]||[]){
    const k=JSON.stringify(row.slice(1)),v=groups.get(k)||[[],[]];v[idx].push(row[0]);groups.set(k,v)
   }
   for(const [a,b] of groups.values()){const cancel=Math.min(a.length,b.length);
    if(a.length>cancel)out.push(...a.slice(0,a.length-cancel).map(id=>[f,'December 14 only',id,old]));
    if(b.length>cancel)out.push(...b.slice(cancel).map(id=>[f,'Current only',id,latest]));
   }
  }return out;
 }
 const qualified=after.sites.filter(s=>s[pairIndex]&&s[pairIndex]===oldSites.get(s[0])).map(s=>({site:s,d:delta(s)}));
 const example=qualified.find(x=>x.d.length>20&&x.d.some(r=>r[3]===old)&&x.d.some(r=>r[3]===latest)&&new Set(x.d.map(r=>r[0])).size>=2)||qualified.find(x=>x.d.some(r=>r[3]===old)&&x.d.some(r=>r[3]===latest));
 const empty=qualified.find(x=>!x.d.length);assert(example&&empty);
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 const result={runtime:ref,liveAssets,sourceRows:example.d.length,fixture:example.site[0],pair:example.site[pairIndex],widths:[],controls:[]};
 const url=(s,on,utm='')=>base+'product/'+utm+'#commercial?'+new URLSearchParams({context:'building-water',site:s[0],...(on?{changes:1}:{})});
 async function start(w,fail=false){const c=await browser.newContext({viewport:{width:w,height:900},acceptDownloads:true,serviceWorkers:'block'}),errors=[],requests=[];
 await c.route('**/*',async r=>{try{const t=new URL(r.request().url()),p=t.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(t.origin!=='http://localhost:8120')return await r.abort();
 requests.push(p);if(fail&&p===oldPath)return r.fulfill({status:503,body:'temporary archive outage'});
 const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+t.search):{status:404,body:Buffer.from('')};
 await r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
 }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}});const p=await c.newPage();p.setDefaultTimeout(35000);p.on('pageerror',e=>errors.push(e.message));return {c,p,errors,requests}}
 const region=p=>p.locator('#water-city-change-review'), browse=p=>p.locator('#water-city-change-rows'), list=p=>browse(p).locator('li a');
 try{
 for(const w of [390,768,1024,1440,1920,2560,3440]){const {c,p,errors,requests}=await start(w);
 try{await p.goto(url(example.site,false,'?utm_source=qa'));const entry=region(p).getByRole('link',{name:'Review building changes',exact:true});await entry.waitFor();assert(!requests.includes(oldPath));
 await entry.click();await browse(p).getByRole('heading',{name:'Inspect changed source rows'}).waitFor();
 assert.equal(await list(p).count(),Math.min(20,example.d.length));
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'document overflow '+w);
 if(w===390){
  const observed=[];for(let i=0;i<Math.ceil(example.d.length/20);i++){observed.push(...await list(p).evaluateAll(as=>as.map(a=>{const p=new URLSearchParams(new URL(a.href).hash.split('?')[1]);return [p.get('family'),a.textContent.split(' · ')[0],p.get('record'),p.get('pack')]})));if(i+1<Math.ceil(example.d.length/20))await browse(p).getByRole('button',{name:'More changed rows'}).click()}
  const expectedCounts={};for(const r of example.d)expectedCounts[r.slice(0,2).join('|')]=(expectedCounts[r.slice(0,2).join('|')]||0)+1;
  const observedCounts={};for(const r of observed)observedCounts[r.slice(0,2).join('|')]=(observedCounts[r.slice(0,2).join('|')]||0)+1;
  assert.deepEqual(observedCounts,expectedCounts);
  const edition=browse(p).getByRole('combobox',{name:'Edition side'}),family=browse(p).getByRole('combobox',{name:'Source family'});
  for(const [str,sha] of [['Current only',latest],['December 14 only',old]]){
   await edition.selectOption(str);const f=example.d.find(r=>r[1]===str)[0];await family.selectOption(f);
   const feed=list(p).first(),dest=await feed.getAttribute('href');assert(dest.includes(sha));
   await feed.focus();await p.keyboard.press('Enter');await p.locator('#water-exact-record').waitFor();
   assert.equal(new URLSearchParams(new URL(p.url()).hash.split('?')[1]).get('pack'),sha);
   await p.getByRole('link',{name:'Return to building edition comparison',exact:true}).click();await browse(p).waitFor();
  }
  const got=p.waitForEvent('download');await region(p).getByRole('button',{name:'Export building changes CSV',exact:true}).click();const d=await got,parts=[];for await(const a of await d.createReadStream())parts.push(a);
  const rows=parse(Buffer.concat(parts).toString());assert.equal(rows.length,example.d.length+1);
  for(const r of rows.slice(1)){const u=new URL(r[8]);assert(!u.search);const p=new URLSearchParams(u.hash.split('?')[1]);assert.equal(p.get('pack'),r[7]);assert.equal(p.get('record'),r[5]);}
 }
 assert.deepEqual(errors,[]);result.widths.push(w)
 }finally{await c.close()}}
 for(const [fixture,outage,txt] of [[empty,false,'No reported row differences'],[example,true,'Could not verify both editions']]){const {c,p}=await start(390,outage);try{
 await p.goto(url(fixture.site,true));await region(p).getByText(new RegExp(txt)).waitFor();assert.equal(await list(p).count(),0);
 if(outage)assert.equal(await region(p).getByRole('button',{name:'Export building changes CSV'}).count(),0);
 result.controls.push(txt);
 }finally{await c.close()}}
 console.log(JSON.stringify(result));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
