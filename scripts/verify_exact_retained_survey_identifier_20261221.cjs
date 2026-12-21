
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="b1b9925cc31d074cae754a8cc880b1366c99355a", pins={"product/index.html":"6d466a25b3d923bfaeed0e5e5349c2edb7f61d59","product/product.js":"7c437ec3311484bedecb7bdb1dfdc67b7354815d","product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0"};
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
const dir2='web/cms-qcor-extension/', mfPin='4f056c74aee5d710400dda02cff06c3350f48fa571c883431c9249439d09afe5', fixtures=[['FS-027','191856','34245B-H1','2026-08-26'],['FS-024','019801','BHEW11','2013-05-01'],['FS-026','013401','GS0K11','2023-03-01'],['FS-028','05X0010073','341FC4-H1','2026-02-03'],['FS-029','16L008','31CC84-H1','2026-08-13'],['FS-030','234509','4EQS-H2','2026-03-23']];
const pathFor=(sid,ccn)=>dir2+'shards/'+sid+'-'+String([...ccn].reduce((a,c)=>a+c.charCodeAt(0),0)%32).padStart(2,'0')+'.json';
const make=(f,over={})=>base+'product/#+'.replace('+','additional-regulatory?')+new URLSearchParams({sid:f[0],browse:'surveys',contains:f[1],survey_match:'exact',from:f[3],to:f[3],...over});
async function output(p,title){const pending=p.waitForEvent('download',{timeout:10000});await p.getByRole('button',{name:title,exact:true}).click();const d=await pending,ch=[];for await(const c of await d.createReadStream())ch.push(c);return parse(Buffer.concat(ch).toString('utf8').replace(/^\uFEFF/,''));}
(async()=>{
const head={},lp={};for(const [p,v] of Object.entries(pins)){const b=await file(raw+p),l=await file(live+p);assert.equal(b.status,200);assert.equal(git(b.body),v);assert.equal(l.status,200);head[p]=sha(b.body);lp[p]=git(l.body);}
const html=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(html.includes(n+'?v='+head['product/'+n].slice(0,16)));
const manifest=await source(dir2+'manifest.json',mfPin),expected={};for(const f of fixtures){const key=pathFor(...f).split('/').pop().slice(0,-5),pin=manifest.shards[key].sha256;const shard=await source(pathFor(...f),pin);expected[f[0]]={rows:shard.records[f[1]].rows.filter(x=>x[1]===f[2]&&x[2]===f[3]),pin};assert(expected[f[0]].rows.length);}
const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});const report={runtime:ref,pins,sha256:head,liveAssets:lp,manifest:mfPin,journeys:[],controls:[]};
try{
async function ctx(w,mode,f){const cx=await browser.newContext({viewport:{width:w,height:950},acceptDownloads:true,serviceWorkers:'block'}),hits=[],errors=[];
await cx.route('**/*',async route=>{try{const u=new URL(route.request().url()),p=u.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(u.origin!=='http://localhost:8120')return route.abort();
if(p===dir2+'manifest.json'||p.startsWith(dir2+'shards/'))hits.push(p);
if(p.startsWith(dir2+'shards/')&&(mode==='one'&&p!==pathFor(...f)||mode==='target503'&&p===pathFor(...f)))return route.fulfill({status:503,body:'Unavailable',contentType:'text/plain'});
const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+u.search):{status:404,body:Buffer.from('')};const typ=p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json';
return route.fulfill({status:a.status,body:a.body,contentType:typ});}catch(e){errors.push(e.message);await route.abort().catch(()=>{});}});
const page=await cx.newPage();page.setDefaultTimeout(13000);page.on('pageerror',e=>errors.push(e.message));return {cx,page,hits,errors};}
let index=0;
for(const w of [390,768,1024,1440,1920,2560,3440]){
 const f=fixtures[index++%fixtures.length], c=await ctx(w,'one',f),{page:p,hits,errors}=c;
 try{
 await p.goto(make(f));const row=p.locator('#survey-groups tbody tr');await row.first().waitFor();assert.equal(await row.count(),1);assert.equal(await row.locator('td').first().innerText(),f[1]);assert.deepEqual([...new Set(hits)].sort(),[dir2+'manifest.json',pathFor(...f)].sort());
 const group=await output(p,'Export all matching survey rows (CSV)'),col=fields(group),src=expected[f[0]].rows;
 assert.deepEqual(col.source_ordinal,src.map(x=>String(x[0])));assert(col.source_ccn.every(v=>v===f[1]));assert(col.source_id.every(v=>v===f[0]));assert(col.source_state.every(v=>v===''));assert(col.survey_event_id.every(v=>v===f[2]));assert(col.survey_date.every(v=>v===f[3]));
 assert(col.exact_group_url.every(v=>new URL(v).search===''&&new URLSearchParams(new URL(v).hash.split('?')[1]).get('ccn')===f[1]));
 await row.getByRole('link',{name:f[2],exact:true}).click();await p.locator('#survey-row-list tbody tr').nth(src.length-1).waitFor();assert.deepEqual(await output(p,'Export this survey group (CSV)'),group);
 await p.getByRole('link',{name:'Back to survey results',exact:true}).click();await row.first().waitFor();assert.equal(await p.getByRole('searchbox',{name:'Complete reported identifier'}).inputValue(),f[1]);assert.equal(await p.getByRole('combobox',{name:'Search by'}).inputValue(),'exact');
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 if(w===390||w===1440){
 await p.getByRole('searchbox',{name:'Complete reported identifier'}).fill(f[1].slice(0,3));await p.getByRole('button',{name:'Find surveys',exact:true}).click();assert.equal(await p.locator('input[name=contains]').evaluate(e=>e.validity.customError),true);
 await p.getByRole('searchbox',{name:'Complete reported identifier'}).fill(f[1].toLowerCase());const date=p.locator('input[name=from]');await date.fill('');await p.getByRole('button',{name:'Find surveys',exact:true}).click();await p.waitForFunction(ccn=>!location.hash.includes('from=')&&location.hash.includes('survey_match=exact')&&document.querySelector('input[name=from]')?.value===''&&document.querySelector('input[name=contains]')?.value===ccn,f[1]);await row.first().waitFor();assert.equal(await p.getByRole('searchbox',{name:'Complete reported identifier'}).inputValue(),f[1]);await p.goBack();await p.waitForFunction(day=>location.hash.includes('from=')&&document.querySelector('input[name=from]')?.value===day,f[3]);await row.first().waitFor();
 }
 assert.deepEqual(errors,[]);
 report.journeys.push({width:w,family:f[0],id:f[1],event:f[2],day:f[3],ordinal:src.map(x=>x[0]),shard:pathFor(...f),pin:expected[f[0]].pin,paths:[...new Set(hits)]});
 }finally{await c.cx.close();}
}
const f=fixtures[0];for(const [name,url,mode,msg] of [
 ['target503',make(f),'target503','The exact reported identifier could not be verified. No substitute results or exports are available.'],
 ['partial',make(f,{contains:'191'}),'one','Survey link unavailable'],
 ['duplicate',make(f)+'&contains=191856','one','Survey link unavailable'],
 ['mixed-detail',make(f,{ccn:'111111',survey_id:f[2],survey_day:f[3],survey_pin:manifest.sources[f[0]].source_sha256}),'one','Survey link unavailable'],
 ['date-excluded',make(f,{from:'2010-01-01',to:'2010-01-01'}),'one','No survey groups match this exact reported identifier and these filters. This does not establish compliance.'],
 ['legacy-missing-shard',make(f,{survey_match:''}),'one','The complete survey family could not be verified. No partial results or exports are available.']
]){const c=await ctx(390,mode,f);try{await c.page.goto(url);await c.page.getByText(msg,{exact:true}).waitFor();assert.equal(await c.page.locator('#survey-groups,#survey-row-list').count(),0);assert.equal(await c.page.getByRole('button',{name:/Export .*survey rows/}).count(),0);if(['partial','duplicate','mixed-detail'].includes(name))assert.equal(c.hits.length,0);report.controls.push(name);}finally{await c.cx.close();}}
const legacy=await ctx(1440,'none',f);try{await legacy.page.goto(make(f,{survey_match:''}));const row=legacy.page.locator('#survey-groups tbody tr');await row.first().waitFor();assert.equal(await row.count(),1);assert.equal(await legacy.page.getByRole('searchbox',{name:'Identifier or event contains'}).inputValue(),f[1]);assert.equal(new Set(legacy.hits).size,33);report.controls.push('legacy-complete-33-assets');}finally{await legacy.cx.close();}
}finally{await browser.close();}
console.log(JSON.stringify(report));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
