
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="1b9f0c9565fc4629cb563610619aa196aec7ad3b",pins={"product/client.css":"c97ed5667c5fea79f106af4e340b4993eef1b10b","product/index.html":"6b77d9f01885dcc69824cf7a4fafc3848dd9d804","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"8fdaa0260233746f6df94c8d3c6906339acea80e"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
(async()=>{
 const liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200,p);assert.equal(l.status,200,p);assert.equal(git(a.body),v,p);liveAssets[p]=git(l.body);if(p.endsWith('.js'))new(require('node:vm').Script)(a.body.toString())}
 const ht=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(ht.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));
 const cp='web/nursing-chain-evidence.json',cs='93c9c581f78511e79a22255524c14f2b34a62545598a8633eea6bb6efab22322', release='2026-10-28';
 const s=await get(cp,cs),d=await get('web/public-directory/nursing.json','36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce');
 const dues=new Map(d.records.map(x=>[x.state+':'+x.ccn,x.name])),members=new Map(),states=new Map(),cats=new Map(s.groups.map(([id,name,count])=>[id,{id,name,count}]));
 for(const [ccn,st,id] of s.members){
  const k=st+':'+ccn;assert(dues.has(k)&&!members.has(k)&&(id===null||cats.has(id)));members.set(k,id);
  if(id!==null){if(!states.has(id))states.set(id,new Map());const m=states.get(id);m.set(st,[...(m.get(st)||[]),k]);}
 }
 assert.equal(s.groups.length,612);assert.equal(members.size,14686);assert.equal([...members.values()].filter(v=>v!==null).length,10227);
 for(const [id,group] of cats)assert.equal(group.count,[...(states.get(id)??new Map()).values()].flat().length);
 const max=[...cats.values()].sort((a,b)=>b.count-a.count)[0], gn=states.get(max.id);
 const [mainState,mainKeys]=[...gn].find(([_,k])=>k.length>=2),second=[...gn].find(([st])=>st!==mainState)[1][0];
 const split=[...members].find(([key,id])=>id!==null&&id!==max.id&&key.startsWith(mainState+':'))[0];
 const nill=[...members].find(([key,id])=>id===null&&key.startsWith(mainState+':'))[0];
 const missing=[...['000000','ZZZZZZ','999999']].find(k=>!dues.has(mainState+':'+k));assert(missing);
 const keys=[...mainKeys.slice(0,2),second,split,nill,mainState+':'+missing];
 const saved=keys.map(k=>{const [state,ccn]=k.split(':');return {source:'nursing',state,ccn,name:dues.get(k)||'Fixture unmatched public source key',release}});
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 const start=base+'product/?utm_campaign=qa#portfolio-evidence?source=nursing',box=p=>p.locator('#portfolio-affiliations[data-ready="true"]');
 async function open(w,fail=''){
  const ctx=await browser.newContext({viewport:{width:w,height:900},serviceWorkers:'block',acceptDownloads:true}),errors=[],requests=[];
  await ctx.addInitScript(a=>localStorage.setItem('facilitysignal.public.portfolio.v1',JSON.stringify(a)),saved);
  await ctx.route('**/*',async r=>{try{const u=new URL(r.request().url()),p=u.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(u.origin!=='http://localhost:8120')return await r.abort();requests.push(p);
   if(p===fail)return r.fulfill({status:503,body:'controlled public-source failure'});
   const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+u.search):{status:404,body:Buffer.from('')};
   await r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
  }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}});
  const p=await ctx.newPage();p.setDefaultTimeout(45000);p.on('pageerror',e=>errors.push(e.message));return {ctx,p,errors,requests};
 }
 function expect(states='',fail=''){
  const use=states?saved.filter(r=>r.state===states):saved;
  const cnt=new Map();for(const {state,ccn} of use){const id=members.get(state+':'+ccn);if(id)cnt.set(id,(cnt.get(id)||0)+1)}
  return use.map(r=>{
   const k=r.state+':'+r.ccn,id=members.get(k),g=fail?null:cats.get(id);
   const status=!dues.has(k)?fail.endsWith('/nursing.json')?'directory_unavailable':'no_exact_directory_match':fail?fail.endsWith('/nursing.json')?'directory_unavailable':'group_source_unavailable':id===null?'no_group_reported':'reported_group';
   return [r.state,r.ccn,r.name,fail.endsWith('/nursing.json')?'':dues.get(k)||'',release,status,fail?'':cs,g?String(g.id):'',g?.name||'',g?String(cnt.get(g.id)):'',g?String(g.count):'',g?base+'product/#organizations?'+new URLSearchParams({id:g.id}):''];
  });
 }
 async function check(p,state='',fail=''){
  await box(p).waitFor();const evt=p.waitForEvent('download');await box(p).getByRole('button',{name:'Export reported nursing groups'}).click();const d=await evt,st=await d.createReadStream(),bb=[];for await(const b of st)bb.push(b);
  const [head,...rows]=parse(Buffer.concat(bb).toString('utf8').replace(/^\uFEFF/,''));assert.equal(head[9],'exact_saved_provider_records');assert.equal(head[10],'publisher_group_provider_records');assert.deepEqual(rows,expect(state,fail));assert.equal(await p.locator("#portfolio-affiliation-providers tbody tr td:first-child small.notice").count(),rows.length);assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));return rows.length;
 }
 const widths=[],controls=[];
 try{
 for(const w of [360,390,640,768,1024,1440,1920]){
  const {ctx,p,errors,requests}=await open(w);await p.goto(start);
  await p.getByRole('link',{name:'Check reported nursing groups',exact:true}).waitFor();assert(!requests.includes(cp));
  await p.getByRole('link',{name:'Check reported nursing groups',exact:true}).click();await check(p);
  assert.equal(requests.filter(x=>x===cp).length,1);
  if([390,1440].includes(w)){
   await box(p).scrollIntoViewIfNeeded();console.log('SCREEN'+w+' '+(await p.screenshot({type:'jpeg',quality:39,clip:{x:0,y:0,width:w,height:610}})).toString('base64'));
   const l=p.locator('#portfolio-affiliation-groups').getByRole('link').first(),a=await l.getAttribute('href');await l.click();await p.waitForURL(u=>u.hash===a);
   await p.locator('#content[data-ready="organizations"]').waitFor();assert((await p.locator('#content').innerText()).includes(max.name));await p.goBack();await check(p)
  }
  await p.locator('#content form.filterbar select[name=state]').first().selectOption(mainState);
  await p.getByRole('button',{name:'Apply scope',exact:true}).click();await p.waitForURL(u=>u.hash.includes('state='+mainState));await check(p,mainState);
  await p.getByRole('link',{name:'Hide reported groups',exact:true}).click();await p.getByRole('link',{name:'Check reported nursing groups',exact:true}).waitFor();
  assert.deepEqual(errors,[]);widths.push(w);await ctx.close()
 }
 for(const fail of [cp,'web/public-directory/nursing.json']){
  const {ctx,p,errors}=await open(390,fail);await p.goto(start+'&affiliations=1');await check(p,'',fail);assert.equal(await p.locator('#portfolio-affiliation-groups').count(),0);assert.deepEqual(errors,[]);await ctx.close();
  controls.push(fail===cp?'group-source-503-not-unassigned':'directory-503-no-group-inference');
 }
 console.log('RESULT '+JSON.stringify({runtime:ref,liveAssets,widths,controls,national:{groups:612,members:members.size,assigned:10227},group:max,fixtures:saved.map(x=>[x.state,x.ccn,members.get(x.state+':'+x.ccn)??null]),mainState,expected:expect()}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
