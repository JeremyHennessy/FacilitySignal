
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="2cda8a90bf74df1bb0a034cdcdc387ca9373b038", pins={"product/index.html":"f6e8375139ad5741d7385ea0c464547d29d89250","product/product.js":"2d316151daa964da182755574975dfbf940d01bf","product/client.css":"0d85e4ec199f749c4808d227f067e6e3fa14d74e","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0"};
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
const packs={
 snf:['web/cms-snf-expenses/statement.json','f3d7547a84713553d25f863c07eb4e00ac8561d8e84a69b83c1762794ca4ffc7'],
 base:['web/cms-hospital-fy2024/property-periods.json','b4aa66f4d1d3022a2edef36ef2c971ca6b5f042f04166fd405e9b59f3faf11d4'],
 detail:['web/cms-hospital-fiscal-detail/statement.json','6a4aacb73dfd4fb9e1e4c7036869fc4e56b7981206c2ab7bafc38a98993a1b36']
}, cap={nursing:'fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f',hospital:'48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5'};
const snfIds=['buildings','equipment','plant','laundry','housekeeping','salaries','other','trial_balance','total_costs','charges'];
const edition=s=>cap[s]+'.'+(s==='nursing'?packs.snf[1]:packs.base[1]+'.'+packs.detail[1]);
const href=(f,o={})=>base+'product/#cost-evidence?'+new URLSearchParams({source:f.source,state:f.state,ccn:f.ccn,report:f.report,measure:f.measure,edition:edition(f.source),...o});
const reportHref=f=>base+'product/#historical-report?'+new URLSearchParams({source:f.source,state:f.state,ccn:f.ccn,report:f.report});
const numericState=v=>v===null?'not_reported':v===0?'reported_zero':v<0?'reported_negative':'reported_positive';
const names=['source','form','provider','state','ccn','report_key','period_begin','period_end','measure_id','measure_label','amount_usd','amount_state','accounting_basis','cms_coordinate','source_sha256','projection_sha256','exact_evidence_url'];
async function download(p){const pending=p.waitForEvent('download',{timeout:17000});await p.getByRole('button',{name:'Export this accounting measure (CSV)',exact:true}).click();const d=await pending,ch=[];for await(const c of await d.createReadStream())ch.push(c);return parse(Buffer.concat(ch).toString('utf8').replace(/^\uFEFF/,''));}
(async()=>{
 const liveAssets={};
 for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200);assert.equal(git(a.body),v);assert.equal(l.status,200);liveAssets[p]=git(l.body);if(p.endsWith('.js')) new (require('node:vm').Script)(a.body.toString());}
 const html=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(html.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));
 const [snf,hos]=await Promise.all([source(...packs.snf),source(...packs.base)]);
 const sc=snf.records.find(t=>t[0][1]==='035070'&&t[0][2]==='AZ'&&t[1][2]>0);
 const hc=hos.records.find(t=>t[0][1]==='031309'&&t[0][2]==='AZ'&&t[1][0]!==null);
 function pair(pack,a){const peer=pack.records.find(t=>t[0][2]!==a[0][2]&&t[0][3]===a[0][3]&&t[0][4]===a[0][4]);assert(peer);return [a,peer];}
 const fs=[{type:'nursing',measure:'plant',pack:packs.snf[1],i:2,rows:pair(snf,sc)},{type:'hospital',measure:'maintenance',pack:packs.base[1],i:0,rows:pair(hos,hc)}];
 function url(f,p={}){return base+'product/#fiscal-evidence?'+new URLSearchParams({source:f.type,edition:edition(f.type),reports:f.rows.map(([a])=>[a[2],a[1],a[0]].join(':')).join('|'),...p});}
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 const report={runtime:ref,liveAssets,journeys:[],controls:[]};
 const selector=p=>p.getByRole('combobox',{name:'Accounting measure to include',exact:true});
 const btn=p=>p.getByRole('button',{name:'Download evidence brief CSV',exact:true});
 async function cx(width,baseline=false){
  const c=await browser.newContext({viewport:{width,height:950},acceptDownloads:true,serviceWorkers:'block'}),errors=[],requests=[];
  await c.route('**/*',async r=>{try{const u=new URL(r.request().url()),p=u.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(u.origin!=='http://localhost:8120')return r.abort();
    if(p.startsWith('web/hcris-capacity/'))requests.push(p);
    const a=Object.hasOwn(pins,p)?await file((baseline?'https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/424ffc5ac68359456a4004886c0025f81ca62da2/':raw)+p):p.startsWith('web/')?await file(live+p+u.search):{status:404,body:Buffer.from('')};
    return r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
   }catch(e){errors.push(e.message);await r.abort().catch(()=>{});}});
  const p=await c.newPage();p.setDefaultTimeout(60000);p.on('pageerror',e=>errors.push(e.message));return {c,p,errors,requests};
 }
 const go=async(p,href)=>{await p.goto(href);await selector(p).waitFor();};
 async function verify(p,f){
  await btn(p).waitFor();assert.equal(await selector(p).inputValue(),f.measure);
  const share=new URL(await p.getByRole('textbox',{name:'Exact public comparison link'}).inputValue());assert.equal(share.search,'');assert.equal(share.hash,new URL(p.url()).hash);
  const done=p.waitForEvent('download');await btn(p).click();const down=await done,b=[];for await(const c of await down.createReadStream())b.push(c);
  const [head,...rows]=parse(Buffer.concat(b).toString().replace(/^\uFEFF/,''));assert.equal(rows.length,2);
  for(let i=0;i<2;i++){const row=Object.fromEntries(head.map((x,j)=>[x,rows[i][j]])),[coord,values,mask]=f.rows[i],value=values[f.i],split=f.type==='nursing'&&Boolean(mask&(1<<f.i)),state=split?'split_category_withheld':numericState(value===null?null:Number(value));
   assert.deepEqual([row.state,row.ccn,row.report_key,row.period_begin,row.period_end,row.measure_id,row.amount_usd,row.amount_state,row.accounting_projection_sha256],[coord[2],coord[1],coord[0],coord[3],coord[4],f.measure,split||value===null?'':String(value),state,f.pack]);
   const u=new URL(row.exact_comparison_url);assert.equal(u.origin,share.origin);assert.equal(u.pathname,share.pathname);assert.equal(u.search,'');assert.equal(u.hash,share.hash);
  }
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));return share.hash;
 }
 try{
  const old=await cx(390,true);
  try {await go(old.p,url(fs[0]));await selector(old.p).selectOption(fs[0].measure);await btn(old.p).waitFor();await old.p.getByRole('link',{name:'Open exact accounting measure',exact:true}).first().click();await old.p.locator('#public-exact-accounting-evidence').waitFor();await old.p.goBack();await selector(old.p).waitFor();assert.equal(await selector(old.p).inputValue(),'');report.controls.push('parent-loses-measure-on-back');await selector(old.p).selectOption(fs[0].measure);await btn(old.p).waitFor();const oldWidth=await old.p.evaluate(()=>document.documentElement.scrollWidth);assert(oldWidth>390);report.parent390ScrollWidth=oldWidth;}finally{await old.c.close();}
  for(const [j,width] of [390,768,1024,1440,1920,2560,3440].entries()){
   const t=await cx(width),f=fs[j%2],p=t.p;
   try{
    const u=url(f,j===3?{tag_family:'hospital_qcor',tag:'A0000'}:{}).replace('/product/','/product/?utm_source=fiscalqa');
    await go(p,u);await selector(p).selectOption(f.measure);
    const tag=j===3?'A0000':null;
    const hash=await verify(p,f),q=new URLSearchParams(hash.split('?')[1]);assert.equal(q.get('brief_measure'),f.measure);assert.equal(q.get('tag'),tag);
    const ctx=await cx(width);
    try{await go(ctx.p,base+'product/'+hash);await verify(ctx.p,f);}finally{await ctx.c.close();}
    await p.getByRole('link',{name:'Open exact accounting measure',exact:true}).first().click(); await p.locator('#public-exact-accounting-evidence').waitFor();await p.goBack();await verify(p,f);
    await p.locator('#public-fiscal-evidence-brief-rows').getByRole('link',{name:'Open cost report',exact:true}).first().click();await p.getByRole('link',{name:'Back to historical research',exact:true}).click();await verify(p,f);
    assert.deepEqual(t.errors,[]);report.journeys.push({width,type:f.type,measure:f.measure,tag});
   }finally{await t.c.close();}
  }
  for(const [label,u] of [
   ['wrong-form',url(fs[0],{brief_measure:'maintenance'})],['unknown',url(fs[1],{brief_measure:'unknown'})],
   ['duplicate',url(fs[0],{brief_measure:'plant'})+'&brief_measure=plant'],
   ['wrong-edition',url(fs[0],{brief_measure:'plant',edition:'0'.repeat(64)})],
  ]){
   const t=await cx(390);try{await t.p.goto(u);await t.p.getByRole('heading',{name:'Research unavailable',exact:true}).waitFor();assert.equal(await btn(t.p).count(),0);assert.deepEqual(t.requests,[]);report.controls.push(label);}finally{await t.c.close();}
  }
  const t=await cx(390);try{await go(t.p,url(fs[0],{brief_measure:'plant'}));await selector(t.p).selectOption('');await selector(t.p).waitFor();await t.p.waitForURL(u=>!u.hash.includes('brief_measure='));assert.equal(await selector(t.p).inputValue(),'');assert.equal(await btn(t.p).count(),0);report.controls.push('clear-selection');}finally{await t.c.close();}
 }finally{await browser.close();}
 console.log(JSON.stringify(report));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
