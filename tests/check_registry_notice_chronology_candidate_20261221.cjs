
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="f3230691e33920c917432bcd7242897f537ce20a",pins={"product/client.css":"c97ed5667c5fea79f106af4e340b4993eef1b10b","product/index.html":"18b0b325549cc77564881f58714ee897465381f9","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"6c52b4c3d2d180eca140e3425427ea71813aaab4"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
(async()=>{
 const liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200,p);assert.equal(l.status,200,p);assert.equal(git(a.body),v,p);liveAssets[p]=git(l.body);if(p.endsWith('.js'))new(require('node:vm').Script)(a.body.toString())}
 const ht=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(ht.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));
 const pp='web/cms-public-certification-notices/',cm='web/cms-certification/';
 const [manifest,cmf]=await Promise.all([
  get(pp+'manifest.json','ba5a4841dd413564b90a82e3d41377dd16b889e58a75dfcb7430803a47ee5b9a'),
  get(cm+'manifest.json','08f95d8bd09de10ec3ddadae458892e91ffa4c5952e40ad68f0aa780c851cb6d')
 ]);
 const doc=await get(pp+'shards/notices.json',manifest.shards.notices.sha256);
 const all=doc.rows,eligible=all.filter(x=>x[7]&&['qies','iqies'].includes(x[7][0])),hash=manifest.source.source_sha256;
 const compare=(x,y)=>x[1].localeCompare(y[1])||x[0]-y[0];
 const groupKey=x=>JSON.stringify([x[2],x[3],x[7][0],x[7][1],x[7][2],x[7][3]]),counts=new Map();for(const x of eligible)counts.set(groupKey(x),(counts.get(groupKey(x))||0)+1);
 const lookup=x=>base+'product/#certification-registry?'+new URLSearchParams({registry:x[7][0],key:x[7][2]});
 const notice=(x,utm='',edition=true,state=x[3])=>base+'product/'+utm+'#public-notices?'+new URLSearchParams({row:x[0],...(state?{state}:{}),...(edition?{edition:hash}:{})});
 const csvRow=(x)=>[manifest.source.source_id,hash,...x.slice(0,5),x[6],x[7][0],cmf.sources[x[7][0]].source_sha256,cmf.sources[x[7][0]].period,x[7][1],x[7][2],notice(x),lookup(x)].map(String);
 const fixtures=[];for(const n of [204,41,64,15]){
  const x=all[n-1],g=eligible.filter(y=>groupKey(y)===groupKey(x)).sort(compare),[r,o,k,st]=x[7];
  const bucket=r+'-'+String([...k].reduce((a,c)=>a+c.charCodeAt(0),0)%128).padStart(3,'0'),path=cm+'shards/'+bucket+'.json';
  const sh=await get(path,cmf.shards[bucket].sha256),i=sh.records[k];assert.deepEqual(i.record.slice(0,2),[o,st]);assert.equal(sh.source_sha256,cmf.sources[r].source_sha256);
  fixtures.push({a:x,g,path});
 }
 assert.deepEqual(fixtures.map(f=>f.g.map(x=>x[0])),[[244,210,204],[46,41],[64,65],[15]]);
 const none=all.find(x=>x[7]===null&&x[3]), lab=all.find(x=>x[7]?.[0]==='clia');
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 const result={runtime:ref,liveAssets,total:all.length,eligible:eligible.length,groups:counts.size,multi:[...counts.values()].filter(n=>n>1).length,source:hash,fixtureGroups:fixtures.map(f=>f.g.map(x=>x[0])),widths:[],controls:[]};
 async function start(w,fail=''){const c=await browser.newContext({viewport:{width:w,height:900},acceptDownloads:true,serviceWorkers:'block'}),errors=[],requests=[];
  await c.route('**/*',async r=>{try{const t=new URL(r.request().url()),p=t.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(t.origin!=='http://localhost:8120')return await r.abort();
    requests.push(p);if(p===fail)return r.fulfill({status:503,body:'temporary outage'});
    const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+t.search):{status:404,body:Buffer.from('')};
    await r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
  }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}});const p=await c.newPage();p.setDefaultTimeout(25000);p.on('pageerror',e=>errors.push(e.message));return {c,p,errors,requests}}
 async function download(p,btn){const evt=p.waitForEvent('download');await btn.click();const d=await evt, stream=await d.createReadStream(),buf=[];for await(const v of stream)buf.push(v);return parse(Buffer.concat(buf).toString('utf8').replace(/^\uFEFF/,''))}
 const pane=p=>p.locator('#public-notice-chronology'),ready=(p,s)=>p.locator('#public-notice-chronology[data-ready="'+s+'"]').waitFor(),original=p=>p.locator('#public-notice-history');
 async function verify(p,f){
  await ready(p,'true');assert(!((await pane(p).innerText()).includes('Effective termination date')));
  const cells=await pane(p).locator('tbody tr').evaluateAll(rr=>rr.map(r=>Array.from(r.cells).map(t=>t.innerText.trim())));
  assert.deepEqual(cells,f.g.map(x=>[x[1],x[4],(f.a[0]===x[0]?'Selected row ':'Open CMS notice row ')+x[0]]));
  const [header,...items]=await download(p,pane(p).getByRole('button',{name:'Export registry-linked notice chronology'}));assert.equal(header[13],'exact_notice_url');assert.equal(header[14],'registry_lookup_url');assert.deepEqual(items,f.g.map(csvRow));
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 }
 try{
 for(const w of [390,768,1024,1440,1920,2560,3440]){const {c,p,errors,requests}=await start(w);try{
  const f=fixtures[0];await p.goto(notice(f.a,'?utm_source=qa',false));await verify(p,f);
  const jump=pane(p).getByRole('link',{name:'Open CMS notice row 210'});await jump.focus();await p.keyboard.press('Enter');
  await pane(p).getByText('Selected row 210',{exact:true}).waitFor();assert(p.url().includes('edition='+hash));
  await p.goBack();await pane(p).getByText('Selected row 204',{exact:true}).waitFor();await p.goForward();await pane(p).getByText('Selected row 210',{exact:true}).waitFor();
  await p.reload();await pane(p).getByText('Selected row 210',{exact:true}).waitFor();
  assert(requests.includes(f.path));assert(!requests.some(x=>x.startsWith(cm+'shards/')&&x!==f.path));assert.deepEqual(errors,[]);
  result.widths.push(w)
 }finally{await c.close()}}
 for(const f of fixtures.slice(1,3)){const {c,p,errors}=await start(390);try{await p.goto(notice(f.a));await verify(p,f);
  await pane(p).getByRole('link',{name:'Open historical registry lookup'}).click();await p.locator('#certification-history[data-ready="true"]').waitFor();assert.equal(p.url(),lookup(f.a));
  assert.deepEqual(errors,[]);result.controls.push('iQIES '+f.a[0]);
 }finally{await c.close()}}
 for(const [label,u,block,kind] of [['single notice',notice(fixtures[3].a),'','not_found'],['registry shard unavailable',notice(fixtures[0].a),fixtures[0].path,'error'],['wrong-state notice',notice(fixtures[0].a,'',true,'TX'),'','invalid'],['unlinked notice',notice(none),'','not_applicable'],['CLIA untouched',notice(lab),'','clia']]){
  const {c,p,errors,requests}=await start(390,block);try{await p.goto(u);
  if(kind==='invalid'){await p.locator('#public-notice-history[data-ready="invalid"]').waitFor();assert.equal(await pane(p).count(),0);assert(!requests.some(x=>x.startsWith(cm+'shards/')))}
  else if(kind==='not_applicable'){await p.locator('#public-notice-history[data-ready="true"]').waitFor();assert.equal(await pane(p).count(),0);assert(!requests.some(x=>x.startsWith(cm+'shards/')))}
  else if(kind==='clia'){await p.locator('#clia-notice-surveys').waitFor();assert.equal(await pane(p).count(),0);}
  else {await ready(p,kind);assert.equal(await pane(p).getByRole('button',{name:'Export registry-linked notice chronology'}).count(),0);}
  assert.deepEqual(errors,[]);result.controls.push(label);
 }finally{await c.close()}}
 console.log(JSON.stringify(result));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
