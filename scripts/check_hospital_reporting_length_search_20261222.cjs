const BASE="db2c726d6b5446211a9f7e74fe4f0b6d04527e75",pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"dbcf1d307606292ae87f940d53004b9f035fb291","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"b5282c4a42cc6df0ada750ad852bc7d0fcc45705"},edits=[["async function fiscalSearch(p,rows,periods,signal,epoch){","function hospitalFiscalDuration(begin,end){\n if(!fiscalDate(begin)||!fiscalDate(end)||end<begin)return null;\n const days=(Date.parse(end+\"T00:00:00Z\")-Date.parse(begin+\"T00:00:00Z\"))/86400000+1;\n return Number.isSafeInteger(days)&&days>=1?days:null;\n}\nconst hospitalFiscalDurationChoices=[[\"all\",\"Any reporting length\"],[\"under-year\",\"Under 365 days\"],[\"year-length\",\"365 or 366 days\"],[\"over-year\",\"Over 366 days\"]];\nfunction hospitalFiscalDurationBand(days){\n return days===null?null:days<365?\"under-year\":days<=366?\"year-length\":\"over-year\";\n}\nasync function fiscalSearch(p,rows,periods,signal,epoch){"],["const allowed=[\"source\",\"finance\",\"q\",\"state\",\"ccn\",\"period\",\"amount_state\",\"at_least\",\"page\",\"order\"];\n const order=p.order||\"directory\";","const allowed=[\"source\",\"finance\",\"q\",\"state\",\"ccn\",\"period\",\"amount_state\",\"at_least\",\"page\",\"order\",\"duration\"];\n const order=p.order||\"directory\",duration=p.duration||\"all\";"],["need([\"directory\",\"highest\",\"lowest\"].includes(order)&&i>=0&&p.source===\"hospital\"","need(hospitalFiscalDurationChoices.some(([id])=>id===duration)&&[\"directory\",\"highest\",\"lowest\"].includes(order)&&i>=0&&p.source===\"hospital\""],["field(\"Order reports by\",\"order\",order,[[\"directory\",\"Directory order\"],[\"highest\",\"Highest amount first\"],[\"lowest\",\"Lowest amount first\"]])));","field(\"Order reports by\",\"order\",order,[[\"directory\",\"Directory order\"],[\"highest\",\"Highest amount first\"],[\"lowest\",\"Lowest amount first\"]]),field(\"Reporting length\",\"duration\",duration,hospitalFiscalDurationChoices)));"],["app.append(panel(\"Hospital costs and property balances\",form,node(\"p\",\"small\",i>=16?fiscalDetailNote:hospitalLimit),","app.append(panel(\"Hospital costs and property balances\",form,node(\"p\",\"small\",\"Reporting length counts both reported fiscal dates. Amounts are as reported, not annualized. Comparisons still require identical fiscal dates.\"),node(\"p\",\"small\",i>=16?fiscalDetailNote:hospitalLimit),"],["const {provider:r,report:x}=item,v=amount(item);\n  return (!p.state","const {provider:r,report:x}=item,v=amount(item),days=hospitalFiscalDuration(x.period_begin,x.period_end);\n  return (duration===\"all\"||hospitalFiscalDurationBand(days)===duration)&&(!p.state"],["return [c,providerLink(r),reportLink(r,x),x.period_begin+\" to \"+x.period_end,showHospitalAmount(amount(item))]","const days=hospitalFiscalDuration(x.period_begin,x.period_end);\n    return [c,providerLink(r),reportLink(r,x),add(node(\"div\",null,x.period_begin+\" to \"+x.period_end),node(\"div\",\"small\",days===null?\"Reporting length unavailable\":n(days)+\" days (inclusive)\")),showHospitalAmount(amount(item))]"],["if(p.finance||p.amount_state||p.at_least){\n  need(snfPublic()&&p.finance,\"Exact hospital financial research requires the published product\");","if(p.finance||p.amount_state||p.at_least||Object.hasOwn(p,\"duration\")){\n  need(snfPublic()&&p.finance&&(!raw.has(\"duration\")||raw.getAll(\"duration\").length===1&&hospitalFiscalDurationChoices.some(([id])=>id===raw.get(\"duration\"))),\"Invalid hospital reporting-length filter or unpublished financial research\");"]];
function transform(src){for(const [a,b] of edits){if(src.split(a).length!==2)throw Error('Unexpected input '+a);src=src.replace(a,b)}return src;}
const {chromium}=require(process.env.PLAYWRIGHT_MODULE),assert=require('node:assert/strict'),{createHash}=require('node:crypto'),vm=require('node:vm');
const live='https://jeremyhennessy.github.io/FacilitySignal/',raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+BASE+'/',local='http://localhost:8250/FacilitySignal/';
const js='product/product.js',html='product/index.html';
const sha=b=>createHash('sha256').update(b).digest('hex'),git=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const mem=new Map();function get(u){if(!mem.has(u))mem.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(25000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return mem.get(u);}
const statementPath='web/cms-hospital-fiscal-detail/statement.json',statementPin='6a4aacb73dfd4fb9e1e4c7036869fc4e56b7981206c2ab7bafc38a98993a1b36',capPin='48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5',amtPin='b4aa66f4d1d3022a2edef36ef2c971ca6b5f042f04166fd405e9b59f3faf11d4';

const route=(q)=>'#historical-reports?'+new URLSearchParams(q),base={source:"hospital",finance:"net_revenue"};
const capPath='web/hcris-capacity/hospital.json';
const dates=x=>Math.round((new Date(x.period_end+'T12:00:00Z')-new Date(x.period_begin+'T12:00:00Z'))/86400000)+1;
const band=x=>dates(x)<365?'under-year':dates(x)<367?'year-length':'over-year';
const count=(records,v)=>records.filter(x=>band(x)===v).length;
const k=(p,v)=>p.locator('#content[data-ready="'+v+'"]').waitFor({timeout:50000});
const fmt=x=>x.toLocaleString('en-US');
const csvline=x=>x.match(/("(?:[^"]|"")*"|[^,]*)(?:,|$)/g).slice(0,-1).map(v=>v.replace(/,$/,'').replace(/^"|"$/g,'').replace(/""/g,'"'));
(async()=>{
 const baseline={},hosted={};
 for(const [name,pin] of Object.entries(pins)){
  const [a,b]=await Promise.all([get(raw+name),get(live+name)]);assert.equal(a.status,200);assert.equal(b.status,200);assert.equal(git(a.body),pin);
  baseline[name]=a.body;hosted[name]=git(b.body)
 }
 const changed=Buffer.from(transform(baseline[js].toString())),stamp=sha(changed).slice(0,16),baseStamp=sha(baseline[js]).slice(0,16);
 const newHTML=Buffer.from(baseline[html].toString().replace('product.js?v='+baseStamp,'product.js?v='+stamp));assert(!newHTML.equals(baseline[html]));new vm.Script(changed.toString());
 console.log('PINS '+JSON.stringify({js:git(changed),html:git(newHTML),stamp,hosted}));
 const re=await get(live+capPath);assert.equal(re.status,200);assert.equal(sha(re.body),capPin);
 const records=JSON.parse(re.body).records;assert.equal(records.length,3561);
 const bands=['under-year','year-length','over-year'];
 const populations=Object.fromEntries(bands.map(v=>[v,count(records,v)]));assert.equal(Object.values(populations).reduce((a,b)=>a+b),3561);
 const state='MA',subset=records.filter(x=>x.state===state),pick=subset.find(x=>x.report_key==='782555');assert(pick&&dates(pick)===40);
 console.log('SOURCE '+JSON.stringify({populations,state,local:Object.fromEntries(bands.map(v=>[v,count(subset,v)])),pick}));
 const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE,headless:true});
 async function session(w,{edit=true,deep=false,corrupt=false}={}){
  const c=await browser.newContext({viewport:{width:w,height:920},acceptDownloads:true}),p=await c.newPage(),errors=[],fault=[];
  p.on('pageerror',e=>errors.push(e.message));
  await c.route(local+'**',async r=>{
   let path=new URL(r.request().url()).pathname.slice('/FacilitySignal/'.length);if(path==='product/')path=html;
   const a=edit&&path===js?changed:edit&&path===html?newHTML:baseline[path];
   const allowed=/^web\/(?:market-summary\.json$|market-boundaries\.json$|public-directory\/|cms-qcor-hospital\/|hcris-capacity\/hospital\.json$|cms-hospital-fy2024\/property-periods\.json$|cms-hospital-fiscal-detail\/statement\.json$)/.test(path);
   let response=a?{status:200,body:a}:allowed?await get(live+path):{status:404,body:''};
   if(corrupt&&path===capPath){fault.push(path);response={status:200,body:'{}'};}
   return r.fulfill({status:response.status,body:response.body,contentType:path.endsWith('.js')?'text/javascript':path.endsWith('.css')?'text/css':path.endsWith('.json')?'application/json':'text/html'});
  });
  const at=local+'product/?utm_source=review';
  try{
   await p.goto(at+route({...base,state,ccn:pick.ccn}),{waitUntil:'domcontentloaded'});
   if(corrupt){await p.getByText(/could not|mismatch|unavailable/i).first().waitFor();assert.equal(await p.locator('#hospital-expense-results').count(),0);assert.equal(fault.length,1);return}
   await k(p,'historical-reports');
   const control=p.locator('select[name=duration]');
   if(!edit){assert.equal(await control.count(),0);return}
   if(!await control.count())throw Error((await p.locator('#content').innerText()).slice(0,1200));
   await control.selectOption('under-year');await p.getByRole('button',{name:'Find reports',exact:true}).click();await k(p,'historical-reports');
   assert.equal(await control.inputValue(),'under-year');
   const table=p.getByRole('region',{name:'Hospital expense matches'});
   const row=table.getByRole('row').filter({has:p.getByRole('link',{name:pick.report_key,exact:true})});
   assert.match(await row.innerText(),/40 days \(inclusive\)/);assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);
   if(deep){
    const filtered=p.url().split('#')[1];
    await row.getByRole('link',{name:pick.report_key,exact:true}).click();await k(p,'historical-report');
    assert.match(await p.getByRole('heading',{level:1}).innerText(),/782555/);
    await p.goBack();await k(p,'historical-reports');assert.equal(p.url().split('#')[1],filtered);
    await p.goForward();await k(p,'historical-report');await p.getByRole('link',{name:'Back to historical research',exact:true}).click();await k(p,'historical-reports');assert.equal(p.url().split('#')[1],filtered);
    await p.reload();await k(p,'historical-reports');assert.equal(await control.inputValue(),'under-year');
    for(const [scope,label] of [[{state},subset],[{},records]]){
      for(const v of bands){
       await p.goto(at+route({...base,...scope,duration:v}),{waitUntil:'domcontentloaded'});await k(p,'historical-reports');
       await p.getByRole('heading',{name:fmt(count(label,v))+' matching cost reports',exact:true}).waitFor();
       if(v==='under-year'&&scope.state){
        const [dl]=await Promise.all([p.waitForEvent('download'),p.getByRole('button',{name:'Export matching financial measure CSV',exact:true}).click()]);const stream=await dl.createReadStream();const bytes=[];for await(const ch of stream)bytes.push(ch);
        const lines=Buffer.concat(bytes).toString('utf8').trim().split(/\r?\n/).map(csvline);
        assert.deepEqual(lines.slice(1).map(x=>x[3]).sort(),label.filter(x=>band(x)===v).map(x=>x.report_key).sort());
       }
      }
    }
    await p.goto(at+route({...base,duration:'under-year'})+'&duration=year-length',{waitUntil:'domcontentloaded'});
    await p.getByText(/Invalid hospital reporting-length/).first().waitFor();assert.equal(await p.getByRole('region',{name:'Hospital expense matches'}).count(),0);
   }
   assert.deepEqual(errors,[]);console.log('PASS '+w+(deep?' full':''));
  }finally{await c.close()}
 }
 try{
  const widths=[360,390,768,1024,1440,1920,2560,3440];
  for(let i=0;i<widths.length;i+=2)await Promise.all(widths.slice(i,i+2).map(w=>session(w,{deep:w===390||w===1440})));
  await session(390,{edit:false});await session(390,{corrupt:true});
 } finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

