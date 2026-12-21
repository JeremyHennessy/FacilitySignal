const BASE="d0fa11690f1d6f2f0549a860a4f0c4d58e0338a4";
const transform=(input)=>{
 const a=' const [header]=nursingBriefExportRows(null,[],location.href);\n const savedColumns=shared?[]:["saved_name","saved_edition"];';
 const aa=' const [header]=nursingBriefExportRows(null,[],location.href);\n const scope=node("select");scope.id="combined-evidence-view";\n const categories={all:"All evidence",observed:"Retained evidence",not_found:"No match in retained edition",review:"Needs follow-up"};\n for(const [id,title] of Object.entries(categories)){const option=node("option",null,title);option.value=id;scope.append(option)}\n const classify=v=>["reported","reported_zero","retained","exact_historical_group","exact_historical_row","exact_historical_registry_observation"].includes(v.state)?"observed":["no_match","no_retained_rows","no_record","no_report_in_published_cohort","not_assigned_in_edition"].includes(v.state)?"not_found":"review";\n const views=[];\n const update=()=>{for(const view of views)view(scope.value)};\n scope.addEventListener("change",update);\n const savedColumns=shared?[]:["saved_name","saved_edition"];';
 const b='  app.append(panel(r.name+" · "+r.state+" · "+r.ccn,add(controls(),link("Open provider dossier"';
 const bb='  let evidence=node("div");const viewStatus=node("p","small");viewStatus.setAttribute("role","status");\n  views.push(mode=>{\n   const visible=mode==="all"?rows:rows.filter(v=>classify(v)===mode);\n   viewStatus.textContent=n(visible.length)+" of "+n(rows.length)+" evidence entries shown for "+r.name+". These are report entries, not inspection counts.";\n   const nextEvidence=visible.length?namedTable("portfolio-brief-"+(mixed?r.source+"-":"")+r.state+"-"+r.ccn,"Evidence for "+(mixed?sourceLabel(r.source)+" ":"")+r.state+" "+r.ccn,["Evidence section","Metric","Reported value","Evidence status","Edition / period","Source","Drill-down"],visible.map(v=>[v.section,v.metric,v.value===null?nursingBriefStates[v.state]:typeof v.value==="number"?n(v.value):v.value,nursingBriefStates[v.state],v.reported_date?[v.period,"Reported "+v.reported_date].filter(Boolean).join(" · "):v.period,v.source,link(v.reference===null?"Open evidence":"Open "+v.reference,v.href)])):node("p","notice","No entries in this view. This is not a compliance finding.");\n   evidence.replaceWith(nextEvidence);evidence=nextEvidence;\n  });\n  app.append(panel(r.name+" · "+r.state+" · "+r.ccn,add(controls(),link("Open provider dossier"';
 const tail=',namedTable("portfolio-brief-"+(mixed?r.source+"-":"")+r.state+"-"+r.ccn,"Evidence for "+(mixed?sourceLabel(r.source)+" ":"")+r.state+" "+r.ccn,["Evidence section","Metric","Reported value","Evidence status","Edition / period","Source","Drill-down"],rows.map(v=>[v.section,v.metric,v.value===null?nursingBriefStates[v.state]:typeof v.value==="number"?n(v.value):v.value,nursingBriefStates[v.state],v.reported_date?[v.period,"Reported "+v.reported_date].filter(Boolean).join(" · "):v.period,v.source,link(v.reference===null?"Open evidence":"Open "+v.reference,v.href)]))));';
 const c=' if(shared)summary.append(node("p","small","You can share this address.';
 const cc=' const scopeLabel=node("label",null,"Evidence to show");scopeLabel.htmlFor=scope.id;\n summary.append(add(controls(),add(node("div"),scopeLabel,scope)),node("p","small","Needs follow-up includes unverified or unavailable sources, unresolved links, and information not reported. No match means the retained edition did not show a matching entry, not that no event occurred. The CSV always includes the full report."));\n update();\n if(shared)summary.append(node("p","small","You can share this address.';
 const replacements=[[a,aa],[b,bb],[tail,",viewStatus,evidence));"],[c,cc]];
 for(const [old,next] of replacements){
  if(input.split(old).length!==2)throw new Error("Unexpected baseline for "+old.slice(0,80));
  input=input.replace(old,()=>next);
 }
 return input;
};

const {chromium}=require(process.env.PLAYWRIGHT_MODULE);
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const pins={"product/product.js":"b9d7d3c67b345aa883251b61789205b94907f10a","product/index.html":"6b04cec6018ec21aa558abd56acb1769b8f6534e","product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0"};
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
const obs=['reported','reported_zero','retained','exact_historical_group','exact_historical_row','exact_historical_registry_observation'],nom=['no_match','no_retained_rows','no_record','no_report_in_published_cohort','not_assigned_in_edition'];
const classOf=h=>obs.includes(h)?'observed':nom.includes(h)?'not_found':'review';
const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
try{
async function open(w,candidate=true,fail=''){
 const c=await browser.newContext({viewport:{width:w,height:900},acceptDownloads:true,serviceWorkers:'block'}),errors=[];
 await c.route('**/*',async r=>{
 try{const u=new URL(r.request().url()),p=u.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(u.origin!=='http://localhost:8120')return r.abort();
 if(p===fail)return r.fulfill({status:503,body:'temporary source outage'});
 const body=candidate&&p===js?newJs:candidate&&p===html?newHtml:assets[p];
 const x=body?{status:200,body}:p.startsWith('web/')?await get(live+p+u.search):{status:404,body:Buffer.alloc(0)};
 return await r.fulfill({status:x.status,body:x.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.css')?'text/css':p.endsWith('.js')?'text/javascript':'application/json'});
 }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}
 });
 const p=await c.newPage();p.setDefaultTimeout(30000);p.on('pageerror',e=>errors.push(e.message));await p.goto(url,{waitUntil:'domcontentloaded'});await p.getByRole('button',{name:'Download combined evidence CSV'}).waitFor();return {p,c,errors};
}
async function download(p){const e=p.waitForEvent('download');await p.getByRole('button',{name:'Download combined evidence CSV'}).click();const d=await e,b=[];for await(const x of (await d.createReadStream()))b.push(x);return Buffer.concat(b).toString().replace(/^\uFEFF/,'')}
const old=await open(1440,false),original=await download(old.p);assert.equal(await old.p.locator('#combined-evidence-view').count(),0);assert.deepEqual(old.errors,[]);await old.c.close();
const split=s=>{const [h,...rr]=csv(s);return rr.map(r=>Object.fromEntries(h.map((k,i)=>[k,r[i]])))}, rows=split(original);
assert(rows.length>20);assert(rows.some(x=>classOf(x.evidence_state)==='observed'));assert(rows.some(x=>classOf(x.evidence_state)==='not_found'));assert(rows.some(x=>classOf(x.evidence_state)==='review'));
async function check(t,w,sourceRows){
 const select=t.p.getByLabel('Evidence to show',{exact:true});assert.equal(await select.inputValue(),'all');
 for(const mode of ['all','review','not_found','observed','all']){
  await select.selectOption(mode);
  for(const [src,id] of rec){
   const wanted=sourceRows.filter(r=>r.directory_source===src&&r.directory_ccn===id&&(mode==='all'||classOf(r.evidence_state)===mode));
   const tr=t.p.locator('#portfolio-brief-'+src+'-FL-'+id+' tbody tr');assert.deepEqual(await tr.locator('td:nth-child(2)').allTextContents(),wanted.map(r=>r.metric),[w,src,mode].join('/'));
   if(wanted.length){const href=await tr.locator('td:last-child a').evaluateAll(e=>e.map(a=>a.href));assert.deepEqual(href,wanted.map(r=>r.facilitysignal_url));}
  }
 }
 const layout=await t.p.evaluate(()=>({w:innerWidth,scroll:document.documentElement.scrollWidth,scope:document.querySelector('#combined-evidence-view').getBoundingClientRect().toJSON(),overflow:[...document.querySelectorAll('main *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1&&getComputedStyle(e).overflowX==='visible').slice(0,12).map(e=>[e.tagName,e.className,e.getBoundingClientRect().right])}));
 const prior=await open(w,false);const priorW=await prior.p.evaluate(()=>document.documentElement.scrollWidth);await prior.c.close();console.log('LAYOUT '+w+' '+priorW+' '+JSON.stringify(layout));assert.equal(layout.scroll,w);assert(layout.scope.right<=w);
 assert.deepEqual(t.errors,[]);
}
const widths=[360,390,768,1024,1440,1920,2560,3440];
for(const w of widths){const t=await open(w);await check(t,w,rows);if(w===390||w===1440){await t.p.getByLabel('Evidence to show').selectOption('review');assert.equal(await download(t.p),original);}await t.c.close()}
const failed=await open(390,true,'web/cms-qcor-hha-factual/shards/FL.json'), impaired=split(await download(failed.p));
assert(impaired.some(q=>q.directory_source==='home-health'&&q.evidence_state==='source_unavailable'));assert(rows.filter(x=>x.directory_source!=='home-health').length>0);
assert.deepEqual(impaired.filter(x=>x.directory_source!=='home-health'),rows.filter(x=>x.directory_source!=='home-health'));await check(failed,390,impaired);await failed.c.close();
console.log('BROWSER_OK '+JSON.stringify({widths,rows:rows.length,counts:Object.fromEntries(['observed','not_found','review'].map(k=>[k,rows.filter(x=>classOf(x.evidence_state)===k).length])),failed:'HHA source shard 503; other providers unchanged'}));
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
