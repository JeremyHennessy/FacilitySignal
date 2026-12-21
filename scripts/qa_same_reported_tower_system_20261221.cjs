
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="0a649ec1cdec7fda065c6950817e6b52b27cc8d0",pins={"product/client.css":"c8762ab123710f51a6f48451d986ef1897e9dff0","product/index.html":"08789310de55e773915a547714314ace79dfac5c","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"eab90d992138e210e3aea1ac194d60d4ab62b65f"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
(async()=>{
 const liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200,p);assert.equal(l.status,200,p);assert.equal(git(a.body),v,p);liveAssets[p]=git(l.body);if(p.endsWith('.js'))new (require('node:vm').Script)(a.body.toString())}
 const ht=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(ht.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));
 const fams=['FS-094','FS-095'], active='02a8d34a68d6fda12e92fd944c34364440a45d00046897bb6b7f402742427c5b',old='2044e2a4d1ee3f8fb16d92f728cde8b181ab28859f40c80e11efae6903bdc6fc';
 const editions={};for(const [k,p] of [[active,'nyc-property-refresh'],[old,'institutional-water']])editions[k]=await get('web/'+p+'/evidence.json',k);
 function sets(d){
  const row=(r,cols)=>Object.fromEntries(cols.map((x,i)=>[x,r[i]])),out=[];
  for(const siteRow of d.sites){const site=row(siteRow,d.columns['FS-182']);if(!site.bin_bbl)continue;
   const data=d.properties[site.bin_bbl],rs=fams.flatMap(f=>(data[f]||[]).map(x=>({...row(x,d.columns[f]),family:f})));
   for(const a of rs.filter(x=>x.family==='FS-095'))out.push({site,a,rows:rs.filter(x=>String(x.system_id??'').trim()===String(a.system_id??'').trim()),others:rs.filter(x=>String(x.system_id??'').trim()!==String(a.system_id??'').trim())});
  }return out
 }
 const records=sets(editions[active]), hasBoth=x=>x.a.system_id&&x.rows.some(y=>y.family==='FS-094');
 const multi=records.find(x=>hasBoth(x)&&x.others.length), historic=sets(editions[old]).find(hasBoth), single=records.find(x=>x.a.system_id&&!hasBoth(x)), missing=records.find(x=>!String(x.a.system_id??'').trim());
 assert(multi&&historic);const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 const out={runtime:ref,liveAssets,widths:[],control:[],multi:{site:multi.site.row,pair:multi.site.bin_bbl,system:multi.a.system_id,rows:multi.rows.length,excluded:multi.others.length},historic:{site:historic.site.row,rows:historic.rows.length}};
 const u=(x,sha,q='')=>base+'product/'+q+'#commercial?'+new URLSearchParams({context:'building-water',site:x.site.row,family:x.a.family,record:x.a.row,pack:sha,from_family:x.a.family});
 async function start(w){const c=await browser.newContext({viewport:{width:w,height:900},acceptDownloads:true,serviceWorkers:'block'}),errors=[];
 await c.route('**/*',async r=>{try{const t=new URL(r.request().url()),p=t.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(t.origin!=='http://localhost:8120')return await r.abort();
 const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+t.search):{status:404,body:Buffer.from('')};
 await r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
 }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}});const p=await c.newPage();p.setDefaultTimeout(35000);p.on('pageerror',e=>errors.push(e.message));return {c,p,errors}}
 const panel=p=>p.locator('#water-reported-tower-system'), exact=p=>p.locator('#water-exact-record');
 async function check(w,x,stamp,all=false){
 const {c,p,errors}=await start(w);
 try{await p.goto(u(x,stamp,'?utm_source=qa'));await panel(p).waitFor();
 const actual=await panel(p).locator('tbody tr').evaluateAll(rs=>rs.map(r=>r.cells[2].textContent.trim()).sort());
 assert.deepEqual(actual,x.rows.map(y=>y.row).sort());
 assert.equal(await panel(p).getByText('Current source row',{exact:true}).count(),1);
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'document overflow '+w);
 const linked=x.rows.find(y=>y.family==='FS-094'), target=panel(p).getByRole('link',{name:'Open registration row '+linked.row,exact:true});
 if(all){
 await target.focus();await p.keyboard.press('Enter');await p.waitForURL(url=>new URLSearchParams(url.hash.split('?')[1]).get('record')===linked.row);await exact(p).getByText(linked.row,{exact:true}).first().waitFor();
 assert.equal(new URLSearchParams(new URL(p.url()).hash.split('?')[1]).get('pack'),stamp);
 await p.goBack();await exact(p).getByText(x.a.row,{exact:true}).first().waitFor();
 const download=p.waitForEvent('download');await panel(p).getByRole('button',{name:'Export links for this reported system'}).click();
 const d=await download,parts=[];for await(const part of await d.createReadStream())parts.push(part);
 const rows=parse(Buffer.concat(parts).toString());assert.equal(rows.length,x.rows.length+1);
 for(const cols of rows.slice(1)){assert.equal(cols[0],String(x.a.system_id).trim());assert.equal(cols[1],x.site.bin_bbl);assert.equal(cols[7],stamp);
 const uri=new URL(cols[8]);assert.equal(uri.search,'');assert.equal(new URLSearchParams(uri.hash.split('?')[1]).get('record'),cols[3]);}
 const fresh=await c.newPage();await fresh.goto(rows.slice(1).find(a=>a[2]==='FS-094')[8]);await exact(fresh).waitFor();await fresh.close();
 }
 assert.deepEqual(errors,[]);
 }finally{await c.close()}
 }
 try{
 for(const w of [390,768,1024,1440,1920,2560,3440]){await check(w,multi,active,w===390);out.widths.push(w)}
 await check(390,historic,old,true);out.control.push('verified historical related links and exports retain the old edition');
 for(const [x,s] of [[single,'No matching source row'],[missing,'No related system records can be linked']])if(x){const {c,p}=await start(390);try{await p.goto(u(x,active));await panel(p).getByText(new RegExp(s)).waitFor();out.control.push(s)}finally{await c.close()}}
 console.log(JSON.stringify(out));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
