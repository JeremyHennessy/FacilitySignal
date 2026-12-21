
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="5e6b39f7bbd9808a0b5618100881b7a7be944560", pins={"product/index.html":"cd6df3c603e37e26685968752b3d8a1488368c76","product/product.js":"af6385eb99388b8c7ddee4db2c9044deebb74aa0","product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0"};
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
const roots={pch:'web/cms-hospital-pch/',supplemental:'web/cms-hospital-supplemental/'},
packs={pch:'91195ba4c1c52f94a75304cb0cfe6ee85814b357a6d0ef0cff29e351946df330',supplemental:'80d1869940431c4ec4b08e2c0bddb5cca5b156abc57a6a693aceb305eb457973'};
const routeFor=(f,extra={})=>base+'product/#hospital-additional-quality?'+new URLSearchParams({...{kind:f.kind},...(f.state?{state:f.state}:{}),quality_row:String(f.ordinal),quality_pin:f.edition,...extra});
const listFor=f=>base+'product/#hospital-additional-quality?'+new URLSearchParams({kind:f.kind,...(f.state?{state:f.state}:{})});
async function download(p){const pending=p.waitForEvent('download',{timeout:12000});await p.getByRole('button',{name:'Export this quality evidence row (CSV)',exact:true}).click();const d=await pending,ch=[];for await(const c of await d.createReadStream())ch.push(c);return parse(Buffer.concat(ch).toString('utf8').replace(/^\uFEFF/,''));}
(async()=>{
 const head={},liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200);assert.equal(git(a.body),v);assert.equal(l.status,200);head[p]=sha(a.body);liveAssets[p]=git(l.body);}
 const html=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(html.includes(n+'?v='+head['product/'+n].slice(0,16)));
 const manifests={};for(const family of Object.keys(packs))manifests[family]=await source(roots[family]+'manifest.json',packs[family]);
 const fixtures=[];
 for(const [family,kind,wanted] of [
 ['pch','pch-hcahps-hospital','NY'],['pch','pch-hcahps-state','NY'],['pch','pch-hcahps-national',''],['supplemental','supplemental-maternal-hospital','NY']]){
  const m=manifests[family],s=m.sources[kind],tags=Object.keys(m.shards).filter(k=>m.shards[k].dataset===kind);assert(tags.length);
  const key=tags.find(t=>t===kind+'-matched-'+wanted)||tags[0],state=key.endsWith('-all')?wanted:key.split('-').pop(),path=roots[family]+'shards/'+key+'.json',pin=m.shards[key].sha256;
  const q=await source(path,pin),ix=s.fields.findIndex(v=>v.field==='State');
  const row=q.rows.find(r=>ix<0||q.dictionary[r[ix+1]]===state);assert(row);
  fixtures.push({family,kind,state,path,pin,ordinal:row[0],edition:s.source_sha256,id:s.dataset_id,fields:s.fields.map(v=>v.field),values:row.slice(1).map(x=>q.dictionary[x])});
 }
 const w=[390,768,1024,1440,1920,2560,3440], report={runtime:ref,pins,assets:head,liveAssets,manifests:packs,journeys:[],controls:[]};
 const b=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 try{
  async function context(width,unavailable=''){
   const cx=await b.newContext({viewport:{width,height:950},acceptDownloads:true,serviceWorkers:'block'}),errors=[],requests=[];
   await cx.route('**/*',async r=>{try{const u=new URL(r.request().url()),p=u.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(u.origin!=='http://localhost:8120')return r.abort();
    if(p.startsWith(roots.pch)||p.startsWith(roots.supplemental))requests.push(p);
    if(unavailable&&p===unavailable)return r.fulfill({status:503,body:'Unavailable',contentType:'text/plain'});
    const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+u.search):{status:404,body:Buffer.from('')};
    return r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
   }catch(e){errors.push(e.message);await r.abort().catch(()=>{});}});
   const p=await cx.newPage();p.setDefaultTimeout(17000);p.on('pageerror',e=>errors.push(e.message));
   return {cx,p,errors,requests};
  }
  async function verify(p,f){
    const sec=p.locator('#exact-additional-quality-record'),rows=sec.locator('.additional-quality-fields tbody tr');
    await sec.waitFor();assert.equal(await rows.count(),f.fields.length);
    assert.deepEqual(await rows.locator('td:first-child').allTextContents(),f.fields);
    const csv=await download(p);assert.equal(csv.length,2);assert.deepEqual(csv[0],['Source edition','Dataset ID','Source SHA-256','Source ordinal',...f.fields,'Exact FacilitySignal evidence']);
    assert.deepEqual(csv[1].slice(0,-1),['2026-11-12',f.id,f.edition,String(f.ordinal),...f.values]);
    const exportUrl=new URL(csv[1].at(-1));assert.equal(exportUrl.origin,'https://jeremyhennessy.github.io');assert.equal(exportUrl.pathname,'/FacilitySignal/product/');assert.equal(exportUrl.search,'');
    const q=new URLSearchParams(exportUrl.hash.split('?')[1]);assert.equal(q.get('kind'),f.kind);assert.equal(q.get('state')||'',f.state);assert.equal(q.get('quality_row'),String(f.ordinal));assert.equal(q.get('quality_pin'),f.edition);
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    return base+'product/'+exportUrl.hash;
  }
  for(let i=0;i<w.length;i++){
    const width=w[i],f=fixtures[i%4],t=await context(width),p=t.p;
    try{
      if(i===0||i===3){
       await p.goto(listFor(f));
       await p.getByRole('button',{name:'View additional quality source row '+f.ordinal,exact:true}).click();
       await p.getByRole('link',{name:'Open shareable quality evidence',exact:true}).click();
       await verify(p,f);
       await p.goBack();await p.getByRole('button',{name:'View additional quality source row '+f.ordinal,exact:true}).waitFor();
       await p.goForward();await p.locator('#exact-additional-quality-record').waitFor();
      }else{await p.goto(routeFor(f).replace('/product/','/product/?utm_source=campaign-test'));const clean=await verify(p,f);await p.goto(clean);await p.locator('#exact-additional-quality-record').waitFor();}
      assert.deepEqual(t.errors,[]);report.journeys.push({width,kind:f.kind,state:f.state,row:f.ordinal,fieldCount:f.fields.length,exactSource:f.path,sourcePin:f.pin});
    }finally{await t.cx.close();}
  }
  const f=fixtures[0],n=fixtures[2],invalid='This exact quality evidence could not be verified; no other row was substituted.';
  for(const [name,url,outage] of [
   ['stale-edition',routeFor(f,{quality_pin:'0'.repeat(64)}),''],
   ['wrong-state',routeFor(f,{state:'TX'}),''],
   ['national-as-state',routeFor(n,{state:'NY'}),''],
   ['duplicate-ordinal',routeFor(f)+'&quality_row='+f.ordinal,''],
   ['unknown-ordinal',routeFor(f,{quality_row:'999999'}),''],
   ['selected-shard-503',routeFor(f),f.path]
  ]){
   const t=await context(390,outage);try{await t.p.goto(url);await t.p.getByText(invalid,{exact:true}).waitFor();assert.equal(await t.p.locator('#exact-additional-quality-record').count(),0);assert.equal(await t.p.getByRole('button',{name:'Export this quality evidence row (CSV)',exact:true}).count(),0);if(['stale-edition','national-as-state','duplicate-ordinal','unknown-ordinal'].includes(name))assert.equal(t.requests.length,0);report.controls.push(name);}finally{await t.cx.close();}
  }
  const bf=fixtures[2],t=await context(1440,bf.path);
  try{await t.p.goto(routeFor(f));await t.p.getByText('Separate benchmark evidence could not be verified; the original source row above is verified.',{exact:true}).waitFor();await verify(t.p,f);report.controls.push('independent-benchmark-503-keeps-original');}finally{await t.cx.close();}
 }finally{await b.close();}
 console.log(JSON.stringify(report));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
