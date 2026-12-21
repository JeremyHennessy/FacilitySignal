
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="54e938aa0c2a2bb3124d79c48306c27f623be63f", pins={"product/index.html":"d215abebff5b418fdabdcbff2b4671077bcd8399","product/product.js":"230307d9e0efc021d1fc86db356585365c1d9801","product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0"};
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
 const head={},liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200);assert.equal(git(a.body),v);assert.equal(l.status,200);head[p]=sha(a.body);liveAssets[p]=git(l.body);}
 const html=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(html.includes(n+'?v='+head['product/'+n].slice(0,16)));
 const [s,h,d]=await Promise.all(Object.values(packs).map(([p,d])=>source(p,d)));
 const snf=(record,i)=>{const [[report,ccn,state,from,to],values,mask]=record,v=values[i];return {source:'nursing',report,ccn,state,from,to,measure:snfIds[i],coordinate:s.coordinates[i].join('/'),v,status:mask&(1<<i)?'split_category_withheld':numericState(v),src:s.source,projection:packs.snf[1]};};
 const hos=(record,i,measure,coordinate,detail)=>{const [[report,ccn,state,from,to],values]=record,v=values[i]===null?null:Number(values[i]);return {source:'hospital',report,ccn,state,from,to,measure,coordinate,v,status:numericState(v),src:detail?d.puf:h.archive,projection:detail?packs.detail[1]:packs.base[1]};};
 const I=s.records.find(t=>t[0][1]==='035070'&&t[0][2]==='AZ'&&t[1][2]>0);
 const split=s.records.find(t=>(t[2]&(1<<1))!==0);
 const zero=d.records.find(t=>t[0][2]==='AZ'&&t[1][21]===null)||d.records.find(t=>t[1][21]===null);
 assert.equal(s.records.flatMap(x=>x[1]).filter(x=>x===0).length,0);
 assert.equal(d.records.flatMap(x=>x[1]).filter(x=>x===0).length,0);
 assert.equal(h.records.flatMap(x=>x[1]).filter(x=>x!==null&&Number(x)===0).length,0);
 const blank=s.records.find(t=>t[1][1]===null&&!(t[2]&(1<<1)));
 const hp=h.records.find(t=>t[0][2]==='AZ'&&Number(t[1][0])>0), hn=d.records.find(t=>t[0][2]==='AZ'&&Number(t[1][20])<0), hd=d.records.find(t=>t[0][2]==='AZ'&&Number(t[1][15])>0);
 const coord=h.cells[h.order[0]][0];
 const f=[snf(I,2),snf(split,1),hos(zero,21,'contract_direct','S-3 II line 11 column 4',true),hos(hp,0,'maintenance','A line '+Number(coord[1].slice(0,3))+' column '+Number(coord[2].slice(0,3)),false),snf(blank,1),hos(hn,20,'net_income','G-3 line 29 column 1',true),hos(hd,15,'depreciation','A-7 III line 3 column 9',true)];
 const report={runtime:ref,pins,assets:head,liveAssets,packs,journeys:[],controls:[]};
 const b=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 try{
  async function context(width,unavailable=''){
   const cx=await b.newContext({viewport:{width,height:950},acceptDownloads:true,serviceWorkers:'block'}),errors=[],requests=[];
   await cx.route('**/*',async r=>{try{const u=new URL(r.request().url()),p=u.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(u.origin!=='http://localhost:8120')return r.abort();
    if(p.startsWith('web/hcris-capacity/')||Object.values(packs).some(([a])=>a===p))requests.push(p);
    if(unavailable&&p===unavailable)return r.fulfill({status:503,body:'Unavailable',contentType:'text/plain'});
    const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+u.search):{status:404,body:Buffer.from('')};
    return r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
   }catch(e){errors.push(e.message);await r.abort().catch(()=>{});}});
   const p=await cx.newPage();p.setDefaultTimeout(28000);p.on('pageerror',e=>errors.push(e.message));
   return {cx,p,errors,requests};
  }
  async function verify(p,v){
   const sec=p.locator('#public-exact-accounting-evidence');
   await sec.waitFor();assert.equal(await sec.getAttribute('data-amount-state'),v.status);
   const rows=await download(p);assert.equal(rows.length,2);assert.deepEqual(rows[0],names);
   const row=Object.fromEntries(names.map((x,i)=>[x,rows[1][i]]));
   assert.deepEqual([row.source,row.state,row.ccn,row.report_key,row.period_begin,row.period_end,row.measure_id,row.amount_usd,row.amount_state,row.cms_coordinate,row.source_sha256,row.projection_sha256],
    [v.source,v.state,v.ccn,v.report,v.from,v.to,v.measure,v.v===null?'':String(v.v),v.status,v.coordinate,v.src,v.projection]);
   const u=new URL(row.exact_evidence_url);assert.equal(u.origin,'https://jeremyhennessy.github.io');assert.equal(u.pathname,'/FacilitySignal/product/');assert.equal(u.search,'');assert.equal(base+'product/'+u.hash,href(v));
   assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
   return base+'product/'+u.hash;
  }
  for(let i=0;i<7;i++){
   const width=[390,768,1024,1440,1920,2560,3440][i],v=f[i],t=await context(width);const p=t.p;
   try{
    if(i===0||i===3){
     await p.goto(reportHref(v));await p.locator('#public-accounting-report-picker').getByRole('combobox',{name:'Accounting measure',exact:true}).selectOption(v.measure);
     await p.getByRole('button',{name:'Open exact accounting evidence',exact:true}).click();await verify(p,v);
     await p.getByRole('link',{name:'Open the complete cost report',exact:true}).click();await p.getByRole('link',{name:'Back to historical research',exact:true}).waitFor();
     const back=await p.getByRole('link',{name:'Back to historical research',exact:true}).getAttribute('href');assert.equal(base+'product/'+back,href(v));
     await p.getByRole('link',{name:'Back to historical research',exact:true}).click();await p.locator('#public-exact-accounting-evidence').waitFor();
    }else{await p.goto(href(v).replace('/product/','/product/?utm_source=qa'));const exact=await verify(p,v);await p.goto(exact);await p.locator('#public-exact-accounting-evidence').waitFor();}
    report.journeys.push({width,source:v.source,state:v.state,ccn:v.ccn,report:v.report,measure:v.measure,coordinate:v.coordinate,status:v.status,amount:v.v});assert.deepEqual(t.errors,[]);
   }finally{await t.cx.close();}
  }
  const invalid='This exact accounting measure could not be verified. No other report or amount was substituted.';
  for(const [name,url,outage] of [
   ['wrong-edition',href(f[0],{edition:'0'.repeat(64)}),''],['cross-form-measure',href(f[0],{measure:'net_income'}),''],
   ['duplicate-provider',href(f[0])+'&ccn='+f[0].ccn,''],['wrong-state',href(f[0],{state:'NY'}),''],
   ['wrong-report',href(f[0],{report:f[1].report}),''],['selected-supplement-503',href(f[5]),packs.detail[0]]
  ]){
   const t=await context(390,outage);try{await t.p.goto(url);await t.p.getByText(invalid,{exact:true}).waitFor();assert.equal(await t.p.locator('#public-exact-accounting-evidence').count(),0);assert.equal(await t.p.getByRole('button',{name:'Export this accounting measure (CSV)',exact:true}).count(),0);if(['wrong-edition','cross-form-measure','duplicate-provider'].includes(name))assert.equal(t.requests.length,0);report.controls.push(name);}finally{await t.cx.close();}
  }
  const t=await context(1440,packs.detail[0]);
  try{await t.p.goto(href(f[3]));await verify(t.p,f[3]);report.controls.push('base-measure-retained-with-supplement-outage');}finally{await t.cx.close();}
  const peer=s.records.find(r=>r[0][2]==='VA'&&r[0][1]==='495140'&&r[0][3]===f[0].from&&r[0][4]===f[0].to)||s.records.find(r=>r[0][2]==='VA'&&r[0][1]!==f[0].ccn&&r[0][3]===f[0].from&&r[0][4]===f[0].to);
  assert(peer);const t2=await context(1440);
  try{const [rr,cc,st]=peer[0];const compare=base+'product/#fiscal-evidence?'+new URLSearchParams({source:'nursing',edition:edition('nursing'),reports:f[0].state+':'+f[0].ccn+':'+f[0].report+'|'+st+':'+cc+':'+rr});
   await t2.p.goto(compare);const chooser=t2.p.getByRole('combobox',{name:'Accounting measure to include',exact:true});await chooser.selectOption('plant',{timeout:70000});
   const l=t2.p.getByRole('link',{name:'Open exact accounting measure',exact:true});assert.equal(await l.count(),2);
   await l.first().click();await verify(t2.p,f[0]);await t2.p.goBack();await chooser.waitFor({timeout:70000});report.compareReturn=true;
  }finally{await t2.cx.close();}
 }finally{await b.close();}
 console.log(JSON.stringify(report));
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
