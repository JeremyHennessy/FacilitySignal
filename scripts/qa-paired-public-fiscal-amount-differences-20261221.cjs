
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="32355eb915c18149ca256d6fa18535c9a58e08f2",pins={"product/client.css":"c97ed5667c5fea79f106af4e340b4993eef1b10b","product/index.html":"5f815cc6c8bf47eec0d6d77d2001d04588571fe0","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"4347972a068c339c670daa36fffca1f7e46a92df"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
(async()=>{
 const caps={hospital:['hospital','48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5','222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a','CMS-2552-10'],
  nursing:['snf','fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f','36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce','CMS-2540-10']};
 const hn='web/cms-hospital-fy2024/property-periods.json',hs='b4aa66f4d1d3022a2edef36ef2c971ca6b5f042f04166fd405e9b59f3faf11d4';
 const ns='f3d7547a84713553d25f863c07eb4e00ac8561d8e84a69b83c1762794ca4ffc7',nd='web/cms-snf-expenses/statement.json';
 const hd='6a4aacb73dfd4fb9e1e4c7036869fc4e56b7981206c2ab7bafc38a98993a1b36';
 const dataSha=process.env.FS_HOSPITAL_ACCOUNTING_SHA||hs;
 const [hp,np]=await Promise.all([get(hn,dataSha),get(nd,ns)]);
 const shaFor=t=>t==='hospital'?dataSha:ns;
 const kind={hospital:'maintenance',nursing:'equipment'};
 const cases={};
 for(const t of ['hospital','nursing']){
  const [form,sha,ds,formID]=caps[t],cohort=await get('web/hcris-capacity/'+form+'.json',sha),dir=await get('web/public-directory/'+t+'.json',ds);
  const hs=t==='hospital',idx=hs?0:1,source=hs?hp:np,ed=sha+'.'+shaFor(t)+(hs?'.'+hd:''),by=new Map(dir.records.map(r=>[r.state+':'+r.ccn,r])),reports=new Map(cohort.records.map(r=>[r.report_key,r]));
  const ready=[];
  for(const [identity,m,other] of source.records){
   const [r,ccn,st,begin,end]=identity,x=reports.get(r),record=by.get(st+':'+ccn);
   assert(x&&record);assert.deepEqual([x.ccn,x.state,x.period_begin,x.period_end],identity.slice(1));
   const value=m[idx];const hold=!hs&&!!(other&(1<<idx));
   const status=hold?'split_category_withheld':value===null?'not_reported':value===0?'reported_zero':value<0?'reported_negative':'reported_positive';
   ready.push({r,ccn,st,begin,end,value,status,name:record.name});
  }
  const groups=new Map();for(const x of ready){const k=x.begin+'|'+x.end;if(!groups.has(k))groups.set(k,[]);groups.get(k).push(x)}
  const group=[...groups.values()].sort((a,b)=>b.length-a.length).find(g=>g.some(x=>x.status==='reported_negative')&&g.some(x=>x.status==='reported_positive')&&g.some(x=>x.status==='not_reported')&&(hs||g.some(x=>x.status==='split_category_withheld')));
  assert(group,t);
  const pick=st=>group.find(x=>x.status===st);
  const rows=[pick('reported_positive'),pick('reported_negative'),...(hs?[pick('not_reported')]:[pick('split_category_withheld'),pick('not_reported')])];
  const otherPeriod=ready.find(x=>x.begin!==rows[0].begin||x.end!==rows[0].end);
  const sameMap=new Map();let equal=null;
  for(const x of group){if(x.status!=='reported_positive')continue;const peer=sameMap.get(x.value);if(peer&&peer.ccn!==x.ccn){equal=[peer,x];break}sameMap.set(x.value,x)}
  cases[t]={t,rows,equal,formID,ed,missing:[pick('not_reported'),rows[0]],otherPeriod,kind:kind[t],sha:shaFor(t),sourceRows:source.records.length};
 }
 const liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200,p);assert.equal(l.status,200,p);assert.equal(git(a.body),v,p);liveAssets[p]=git(l.body);if(p.endsWith('.js'))new(require('node:vm').Script)(a.body.toString())}
 const ht=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(ht.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));
 const r=(f,rows=f.rows,m=f.kind)=>'#fiscal-evidence?'+new URLSearchParams({source:f.t,edition:f.ed,reports:rows.map(x=>[x.st,x.ccn,x.r].join(':')).join('|'),brief_measure:m});
 const url=(h)=>base+'product/?utm_campaign=qa'+h, abs=(h)=>base+'product/'+h;
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 async function open(w,fail=''){
  const ctx=await browser.newContext({viewport:{width:w,height:900},serviceWorkers:'block',acceptDownloads:true}),errors=[];
  await ctx.route('**/*',async r=>{try{const t=new URL(r.request().url()),p=t.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(t.origin!=='http://localhost:8120')return await r.abort();
   if(p===fail)return r.fulfill({status:503,body:'public fixture unavailable'});
   const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+t.search):{status:404,body:Buffer.from('')};
   await r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
  }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}});
  const p=await ctx.newPage();p.setDefaultTimeout(45000);p.on('pageerror',e=>errors.push(e.message));return {ctx,p,errors}
 }
 const pane=p=>p.locator('#public-fiscal-measure-differences');
 async function check(p,f,rows=f.rows,fail=false){
  await pane(p).waitFor();const dl=p.waitForEvent('download');await pane(p).getByRole('button',{name:'Export reported amount differences'}).click();
  const d=await dl,bb=[],stream=await d.createReadStream();for await(const b of stream)bb.push(b);
  const [head,...csvRows]=parse(Buffer.concat(bb).toString('utf8').replace(/^\uFEFF/,'')),col=k=>head.indexOf(k);
  const a=rows[0];const fmt=n=>new Intl.NumberFormat('en-US').format(Math.abs(n));
  const pairs=rows.slice(1).map(b=>{
   const state=fail||a.value===null?'reference_amount_unavailable':b.value===null?'peer_amount_unavailable':'calculated',delta=state==='calculated'?b.value-a.value:null;
   return {b,state,delta};
  });
  const url2=x=>abs('#cost-evidence?'+new URLSearchParams({source:f.t,state:x.st,ccn:x.ccn,report:x.r,measure:f.kind,edition:f.ed}));
  assert.equal(csvRows.length,pairs.length);
  const shown=await pane(p).locator('tbody tr').evaluateAll(rr=>rr.map(row=>row.cells[3].innerText.trim()));
  for(const [i,{b,state,delta}] of pairs.entries()){
   const get=(k)=>csvRows[i][col(k)];
   assert.equal(get('reference_report_key'),a.r);assert.equal(get('peer_report_key'),b.r);assert.equal(get('reference_ccn'),a.ccn);assert.equal(get('peer_ccn'),b.ccn);
   assert.equal(get('cms_form'),f.formID);assert.equal(get('period_begin'),a.begin);assert.equal(get('period_end'),a.end);
   assert.equal(get('reference_amount_status'),fail?'source_not_verified':a.status);assert.equal(get('peer_amount_status'),fail?'source_not_verified':b.status);
   assert.equal(get('reference_amount_usd'),String(fail?'':a.value??''));assert.equal(get('peer_amount_usd'),String(fail?'':b.value??''));
   assert.equal(get('peer_minus_reference_usd'),String(delta??''));assert.equal(get('calculation_status'),state);
   assert.equal(get('peer_accounting_url'),fail?'':url2(b));assert.equal(get('reference_accounting_url'),fail?'':url2(a));assert.equal(get('exact_comparison_url'),abs(r(f,rows)));
   assert.equal(shown[i],delta===null?'Not calculable':(delta>0?'+':delta<0?'−':'')+'$'+fmt(delta));
  }
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  return pairs.map(x=>[x.b.r,x.state,x.delta]);
 }
 const widths=[],controls=[],verified={};
 try{
  for(const w of [360,390,640,768,1024,1440,1920]){
   const {ctx,p,errors}=await open(w);
   for(const t of ['hospital','nursing']){
    const f=cases[t];await p.goto(url(r(f)));verified[t]=await check(p,f);
    if((w===390&&t==='nursing')||(w===1440&&t==='hospital')){
      await pane(p).scrollIntoViewIfNeeded();console.log('SCREEN'+w+' '+(await p.screenshot({type:'jpeg',quality:40,clip:{x:0,y:0,width:w,height:540}})).toString('base64'));
      const a=pane(p).getByRole('link',{name:'Open exact accounting measure'}).first(),ref=await a.getAttribute('href');
      await a.click();await p.waitForURL(u=>u.hash===ref);await p.locator('#content[data-ready="cost-evidence"]').waitFor();
      await p.goBack();await check(p,f)
    }
   }
   assert.deepEqual(errors,[]);widths.push(w);await ctx.close()
  }
  {
   const {ctx,p,errors}=await open(390);
   for(const t of ['hospital','nursing']){
    const f=cases[t];await p.goto(url(r(f,f.missing)));await check(p,f,f.missing);
    await p.goto(url(r(f,[f.rows[1],f.rows[0]])));const d=await check(p,f,[f.rows[1],f.rows[0]]);assert(d[0][2]>0);
    if(f.equal){await p.goto(url(r(f,f.equal)));const d0=await check(p,f,f.equal);assert.equal(d0[0][2],0);controls.push(t+'-verified-zero-difference')}
   }
   const f=cases.hospital;
   await p.goto(url(r(f,[f.rows[0],f.otherPeriod])));await p.getByText('Different fiscal periods are not compared. No substitute period selected.').waitFor();assert.equal(await pane(p).count(),0);
   await p.goto(url(r(f,f.rows,'not-a-real-measure')));await p.getByText('This accounting measure is not available',{exact:false}).waitFor();assert.equal(await pane(p).count(),0);
   assert.deepEqual(errors,[]);await ctx.close();controls.push('blank-reference-and-direction','wrong-period-and-measure-no-fallback');
  }
  {
   const {ctx,p,errors}=await open(390,nd);const f=cases.nursing;await p.goto(url(r(f)));await check(p,f,f.rows,true);assert.deepEqual(errors,[]);await ctx.close();controls.push('nursing-503-no-delta');
  }
  console.log('RESULT '+JSON.stringify({runtime:ref,liveAssets,widths,controls,verified,cases}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
