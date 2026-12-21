const BASE="c29d739b279b498ffe7c7294203d47e86d8f5609";
const transform=(input)=>{
const anchor="async function portfolioNursingBrief(p,details,signal,epoch,mixed=false,shared=false){";
const code=String.raw`function combinedRegistryEvidence(sections,signal,epoch,bookmark){
 const sec=panel("Historical CMS registry comparison",
  node("p","small","A separate retained registry edition, not present-day certification, ownership, compliance, or status on the date of a survey or notice. Raw dates and codes are shown as published."));
 sec.id="combined-registry-evidence";sec.dataset.ready="idle";
 const msg=node("p","small");msg.setAttribute("role","status");
 const current=()=>epoch===serial&&!signal.aborted&&sec.isConnected&&location.hash===bookmark;
 const action=button("Load historical registry evidence",async()=>{
  if(!current()||action.disabled)return;
  action.disabled=true;sec.dataset.ready="loading";msg.textContent="Checking exact directory associations in the pinned CMS registry…";
  const results=await Promise.all(sections.map(async({x})=>{
   const r=x.record;if(!r)return {x,state:"directory_unresolved"};
   const scope=certificationScopes[r.source];if(!scope)return {x,state:"not_covered"};
   const [registry,type]=scope;
   try{
    const {item,source}=await loadCertification(registry,r.ccn,signal);
    if(!item)return {x,registry,source,state:"no_match"};
    const row=item.record,p=item.directory_candidates;
    if(row[1]!==r.state||String(Number(row[2]))!==type||p.length!==1||p[0][0]!==r.source||p[0][1]!==r.state||p[0][2]!=="same_state")
     return {x,registry,source,state:"association_unresolved"};
    return {x,registry,source,row,state:"verified",href:route("certification-registry",{registry,key:r.ccn})};
   }catch{return {x,registry,state:"source_unavailable"}}
  }));
  if(!current())return;
  const labels={verified:"Verified historical registry row",no_match:"No row in retained registry",directory_unresolved:"Provider directory record unresolved",not_covered:"Not covered by this registry",association_unresolved:"Exact directory association unresolved",source_unavailable:"Registry source unavailable or not verified"};
  const values=results.filter(z=>z.state==="verified");
  const previous=sec.querySelector("#combined-registry-rows");if(previous)previous.remove();
  const previousExport=sec.querySelector("#combined-registry-download");if(previousExport)previousExport.remove();
  const raw=v=>v===null||v===undefined||v===""?"Not reported":String(v);
  sec.append(namedTable("combined-registry-rows","Historical registry by provider",
   ["Provider","Registry result","Source period","Reported status","Certification date (raw)","Termination / expiration date (raw)","Source row","Evidence"],
   results.map(({x,registry,source,row,state,href})=>[x.saved.name+" · "+x.saved.state+" "+x.saved.ccn,
    labels[state],source?.period??"Not established",raw(row?.[6]),raw(row?.[4]),raw(row?.[5]),raw(row?.[0]),
    href?link("Open registry lookup",href):"No verified link"])));
  const download=button("Download verified registry rows (CSV)",()=>{
   if(!current()||!values.length)return;
   const base=location.origin+location.pathname;
   csv("facilitysignal-combined-historical-registry.csv",[
    ["directory_source","directory_state","directory_ccn","directory_edition","registry","registry_period","registry_manifest_sha256","registry_source_sha256","registry_lookup_url",...certificationFields],
    ...values.map(({x,registry,source,row,href})=>[x.record.source,x.record.state,x.record.ccn,x.record.release,registry,source.period,certificationPin,source.source_sha256,new URL(href,base).href,...row])
   ]);
  },"secondary");
  download.id="combined-registry-download";download.disabled=!values.length;sec.append(download);
  msg.textContent=n(values.length)+" of "+n(results.length)+" provider records have a verified historical registry row. The registry CSV includes verified rows only.";
  const unavailable=results.some(x=>x.state==="source_unavailable");
  action.textContent="Retry unavailable registry sources";action.hidden=!unavailable;action.disabled=!unavailable;
  sec.dataset.ready="true";
 },"secondary");
 sec.append(add(controls(),action),msg);
 return sec;
}
`;
const trigger=' update();\n if(shared)summary.append(node("p","small","You can share this address.';
if(input.split(anchor).length!==2||input.split(trigger).length!==2)throw Error("Baseline mismatch");
return input.replace(anchor,()=>code+anchor).replace(trigger,()=> ' update();\n if(mixed)summary.after(combinedRegistryEvidence(sections,signal,epoch,location.hash));\n if(shared)summary.append(node("p","small","You can share this address.');
};
const {chromium}=require(process.env.PLAYWRIGHT_MODULE);
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const pins={"product/product.js":"f607ca4be771cc27dc23c9a5877af1989c3a9649","product/index.html":"959a666ea3602d9760642444231ce2f5f47c790a","product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0"};
const raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+BASE+'/',live='https://jeremyhennessy.github.io/FacilitySignal/', origin='http://localhost:8120/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const cache=new Map(),get=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(25000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function csv(s){let out=[],row=[],v='',q=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(q&&s[i+1]==='"'){v+=c;i++}else q=!q}else if(!q&&c===','){row.push(v);v=''}else if(!q&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!q&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!q&&!row.length&&!v);return out}
(async()=>{
const assets={};for(const [p,pin] of Object.entries(pins)){const o=await get(raw+p);assert.equal(o.status,200);assert.equal(git(o.body),pin);assets[p]=o.body;}
const js='product/product.js',html='product/index.html';
const newJs=Buffer.from(transform(assets[js].toString())),newHtml=Buffer.from(assets[html].toString().replace('product.js?v='+sha(assets[js]).slice(0,16),'product.js?v='+sha(newJs).slice(0,16)));
assert(!newHtml.equals(assets[html]));new(require('node:vm').Script)(newJs.toString());
console.log('RESULT_PINS '+JSON.stringify({stamp:sha(newJs).slice(0,16),js:git(newJs),html:git(newHtml)}));
const rec=[
['hospital','101304','222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a'],
['home-health','103193','3b244338ff11e39258aa0620a4b3a6f1813c6b8569f0290380f06493e0344d3d'],
['hospice','101545','3e1cf8b371d40e78ad387a76da5487115c455279087b7672a21bfdc3847b1bb4']];
for(const [src,id,pin] of rec){const raw=await get(live+'web/public-directory/'+src+'.json');assert.equal(sha(raw.body),pin);assert.equal(JSON.parse(raw.body).records.filter(r=>r.state==='FL'&&r.ccn===id).length,1)}
const url=origin+'product/#compare?'+new URLSearchParams({providers:rec.map(([s,i,p])=>[s,'FL',i,p].join(':')).join('|')});

const pin='08f95d8bd09de10ec3ddadae458892e91ffa4c5952e40ad68f0aa780c851cb6d';
const source=async (path,hash)=>{const r=await get(live+path);assert.equal(r.status,200,path);assert.equal(sha(r.body),hash,path);return JSON.parse(r.body)};
const mf=await source('web/cms-certification/manifest.json',pin);
const truth=await Promise.all(rec.map(async([src,id,dsha])=>{
  const registry=src==='hospital'?'qies':'iqies',path='web/cms-certification/shards/'+registry+'-'+String([...id].reduce((n,x)=>n+x.charCodeAt(0),0)%128).padStart(3,'0')+'.json', key=path.split('/').at(-1).replace('.json','');
  const file=mf.shards[key]?await source(path,mf.shards[key].sha256):null, item=file?.records[id],row=item?.record;
  const match=Boolean(row&&row[1]==='FL'&&+row[2]==={hospital:1,'home-health':3,hospice:12}[src]&&item.directory_candidates.length===1&&item.directory_candidates[0][0]===src&&item.directory_candidates[0][1]==='FL'&&item.directory_candidates[0][2]==='same_state');
  const target=origin+'product/#certification-registry?'+new URLSearchParams({registry,key:id});
  const dir=await source('web/public-directory/'+src+'.json',dsha),name=dir.records.find(x=>x.state==='FL'&&x.ccn===id).name;
  return {src,id,registry,path,source:mf.sources[registry],row,match,label:row?match?'Verified historical registry row':'Exact directory association unresolved':'No row in retained registry',target,name,edition:dir.release};
}));
assert(truth.some(x=>x.registry==='qies'&&x.match));assert(truth.some(x=>x.registry==='iqies'&&x.match));
console.log('TRUTH '+JSON.stringify(truth.map(x=>[x.src,x.id,x.match,x.row?.[0]])));
const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
try {
async function open(w,candidate=true){
 const c=await browser.newContext({viewport:{width:w,height:900},acceptDownloads:true,serviceWorkers:'block'}),errors=[],state={fail:''};
 await c.route('**/*',async r=>{
 try{
  const u=new URL(r.request().url()),p=u.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(u.origin!=='http://localhost:8120')return r.abort();
  if(p===state.fail)return r.fulfill({status:503,body:'temporary outage'});
  const body=candidate&&p===js?newJs:candidate&&p===html?newHtml:assets[p];
  const x=body?{status:200,body}:p.startsWith('web/')?await get(live+p+u.search):{status:404,body:Buffer.alloc(0)};
  return await r.fulfill({status:x.status,body:x.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.css')?'text/css':p.endsWith('.js')?'text/javascript':'application/json'});
 }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}
 });
 const p=await c.newPage();p.setDefaultTimeout(30000);p.on('pageerror',e=>errors.push(e.message));await p.goto(url,{waitUntil:'domcontentloaded'});await p.getByRole('button',{name:'Download combined evidence CSV'}).waitFor();return {c,p,errors,state};
}
async function download(p,name){const e=p.waitForEvent('download');await p.getByRole('button',{name,exact:true}).click();const d=await e,b=[];for await(const x of (await d.createReadStream()))b.push(x);return Buffer.concat(b).toString().replace(/^\uFEFF/,'')}
const full='Download combined evidence CSV',dl='Download verified registry rows (CSV)',sel='#combined-registry-evidence';
const base=await open(1440,false),prior=await download(base.p,full);assert.equal(await base.p.locator(sel).count(),0);assert.deepEqual(base.errors,[]);await base.c.close();
const field=x=>x==null||x===''?'Not reported':String(x);
async function expect(t,failed=''){
 await t.p.locator(sel+'[data-ready=true]').waitFor();
 const trs=t.p.locator('#combined-registry-rows tbody tr');
 assert.equal(await trs.count(),truth.length);
 for(const [i,e] of truth.entries()){
  const off=e.path===failed, r=off||!e.match?null:e.row;
  const v=await trs.nth(i).locator('td').allTextContents();
  assert.deepEqual(v,[e.name+' · FL '+e.id,off?'Registry source unavailable or not verified':e.label,off?'Not established':e.source.period,field(r?.[6]),field(r?.[4]),field(r?.[5]),field(r?.[0]),r?'Open registry lookup':'No verified link']);
  if(r)assert.equal(await trs.nth(i).locator('a').evaluate(a=>a.href),e.target);
 }
 const [header,...csvRows]=csv(await download(t.p,dl));
 const cols=['directory_source','directory_state','directory_ccn','directory_edition','registry','registry_period','registry_manifest_sha256','registry_source_sha256','registry_lookup_url'];
 assert.deepEqual(header,[...cols,...truth[0].source.fields]);
 assert.deepEqual(csvRows,truth.filter(e=>e.match&&e.path!==failed).map(e=>[e.src,'FL',e.id,e.edition,e.registry,e.source.period,pin,e.source.source_sha256,e.target,...e.row.map(s=>s==null?'':String(s))]));
 assert(await t.p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 assert.deepEqual(t.errors,[]);
}
const widths=[360,390,768,1024,1440,1920,2560,3440];
for(const w of widths){
 const t=await open(w);
 assert.equal(await t.p.locator('#combined-registry-rows').count(),0);
 await t.p.getByRole('button',{name:'Load historical registry evidence'}).click();await expect(t);
 if(w===390||w===1440){
  assert.equal(await download(t.p,full),prior);
  const entry=truth.find(x=>x.match);await t.p.locator('#combined-registry-rows tr').filter({hasText:'FL '+entry.id}).getByRole('link',{name:'Open registry lookup'}).click();
  await t.p.locator('#certification-history[data-ready=true] #certification-results').waitFor();
  assert.equal(t.p.url(),entry.target);assert((await t.p.locator('#certification-results').textContent()).includes(String(entry.row[0])));
  await t.p.goBack();await t.p.getByRole('button',{name:'Load historical registry evidence'}).waitFor();assert.equal(t.p.url(),url);
 }
 await t.c.close();
}
const t=await open(390),fail=truth.find(x=>x.match&&x.registry==='qies').path;
t.state.fail=fail;
await t.p.getByRole('button',{name:'Load historical registry evidence'}).click();await expect(t,fail);
t.state.fail='';await t.p.getByRole('button',{name:'Retry unavailable registry sources'}).click();await expect(t);
await t.c.close();
console.log('BROWSER_OK '+JSON.stringify({widths,providers:truth.map(e=>[e.src,e.id,e.label,e.match?e.row[0]:null]),verified:truth.filter(e=>e.match).length,failureAndRetry:fail}));
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
