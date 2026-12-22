const BASE="38937ccfa8cb8c1d3927cd7887ea8619d2a85956",pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"653f2c1d5a9dc84f421a69f8790c25930430187b","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"952d99baa90a12a70e1511b9413a12b922ef9431"},HELPER="function hospitalOperatingCalculation(revenue,expenses){\n if(revenue===undefined||expenses===undefined)return {status:\"source_unverified\",difference:null};\n if(revenue===null||expenses===null)return {status:\"input_not_reported\",difference:null};\n if(!Number.isSafeInteger(revenue)||!Number.isSafeInteger(expenses))return {status:\"input_outside_range\",difference:null};\n if(revenue<0||expenses<0)return {status:\"negative_input_not_used\",difference:null};\n return {status:\"calculated\",difference:revenue-expenses};\n}\nfunction hospitalOperatingContext(r,x,evidence){\n const values=evidence?hospitalAmountsFor(evidence,r,x):[];\n const ids=[\"net_revenue\",\"operating_expense\",\"net_income\"],items=ids.map(id=>{\n  const i=fiscalMeasures.findIndex(v=>v[0]===id),{pin}=fiscalSource(i);\n  return {id,label:fiscalMeasures[i][1],value:values[i],coordinate:hospitalCoordinate(i),pin,\n   href:publicAccountingEvidenceHref(r,x,id)};\n });\n const [revenue,expense,income]=items,{status,difference}=hospitalOperatingCalculation(revenue.value,expense.value);\n const limit=\"Net patient revenue less reported total operating expenses is a simple comparison of two lines from the same historical report. It is not reported net income, an operating margin, cash flow or a measure of current financial condition.\";\n const labels={calculated:\"Calculated from both reported lines\",source_unverified:\"Source could not be verified\",input_not_reported:\"At least one input was not reported\",input_outside_range:\"An input is outside the supported numeric range\",negative_input_not_used:\"A negative input was preserved but not used\"};\n const reading=v=>v===undefined?\"Source not verified\":v===null?\"Not reported\":showHospitalAmount(v);\n const box=panel(\"Patient revenue and operating expenses\",node(\"p\",\"small\",limit),\n  facts([[\"Net patient revenue less operating expenses\",difference===null?\"Not calculable\":showHospitalAmount(difference)],[\"Calculation status\",labels[status]]]));\n box.id=\"public-hospital-operating-context\";\n const list=node(\"ul\",\"distribution\");\n for(const a of items){\n  const action=a.value===undefined?null:link(\"Open \"+a.label.toLowerCase()+\" evidence\",a.href,\"button secondary\");\n  const wrap=add(node(\"li\"),node(\"h3\",null,a.label),node(\"p\",null,reading(a.value)),node(\"p\",\"small\",\"Reported worksheet: \"+a.coordinate),action);\n  wrap.dataset.operatingInput=a.id;list.append(wrap)\n }\n const dl=button(\"Download revenue and expense context (CSV)\",()=>{\n  const base=location.origin+location.pathname;\n  const href=route(\"historical-report\",{source:r.source,state:r.state,ccn:r.ccn,report:x.report_key});\n  csv(\"facilitysignal-hospital-\"+x.report_key+\"-revenue-expense-context.csv\",[\n   [\"form\",\"state\",\"ccn\",\"report_key\",\"fiscal_period_begin\",\"fiscal_period_end\",\"net_patient_revenue_usd\",\"net_patient_revenue_worksheet\",\"net_patient_revenue_evidence_url\",\n    \"total_operating_expenses_usd\",\"total_operating_expenses_worksheet\",\"total_operating_expenses_evidence_url\",\"revenue_less_expenses_usd\",\"calculation_status\",\n    \"reported_net_income_usd\",\"reported_net_income_worksheet\",\"reported_net_income_evidence_url\",\"statement_source_sha256\",\"public_statement_projection_sha256\",\"exact_report_url\",\"interpretation_limit\"],\n   [\"CMS-2552-10\",r.state,r.ccn,x.report_key,x.period_begin,x.period_end,revenue.value,revenue.coordinate,new URL(revenue.href,base).href,\n    expense.value,expense.coordinate,new URL(expense.href,base).href,difference,status,income.value,income.coordinate,new URL(income.href,base).href,\n    revenue.pin.header.puf,revenue.pin.sha,new URL(href,base).href,limit]\n  ])\n },\"secondary\");\n dl.disabled=items.some(a=>a.value===undefined);\n return add(box,list,add(controls(),dl));\n}\n";
function transform(src){
 const a="async function historicalReport(p,signal,epoch,routeHash){";
 const b="  await addHospitalAmountPanel(app,[{provider:r,report:x}],signal,epoch);\n  if(epoch===serial&&!signal.aborted)await appendHospitalPeriodSurveys(r,x,signal,epoch,back)";
 if(src.split(a).length!==2||src.split(b).length!==2)throw Error("Unexpected exact report baseline");
 return src.replace(a,HELPER+a).replace(b,"  const findings=await addHospitalAmountPanel(app,[{provider:r,report:x}],signal,epoch);\n  if(epoch===serial&&!signal.aborted){app.append(hospitalOperatingContext(r,x,findings));await appendHospitalPeriodSurveys(r,x,signal,epoch,back)}");
}

const {chromium}=require(process.env.PLAYWRIGHT_MODULE),assert=require('node:assert/strict'),{createHash}=require('node:crypto'),vm=require('node:vm');
const live='https://jeremyhennessy.github.io/FacilitySignal/',raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+BASE+'/',local='http://localhost:8220/FacilitySignal/';
const js='product/product.js',html='product/index.html';
const sha=b=>createHash('sha256').update(b).digest('hex'),git=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const mem=new Map();function get(u){if(!mem.has(u))mem.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(25000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return mem.get(u);}
const statementPath='web/cms-hospital-fiscal-detail/statement.json',statementPin='6a4aacb73dfd4fb9e1e4c7036869fc4e56b7981206c2ab7bafc38a98993a1b36',capPin='48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5',amtPin='b4aa66f4d1d3022a2edef36ef2c971ca6b5f042f04166fd405e9b59f3faf11d4';
const num=v=>v===null?'Not reported':(v<0?'−':'')+'$'+Math.abs(v).toLocaleString('en-US');
const calc=new Function(HELPER+'\nreturn hospitalOperatingCalculation')();
for(const [a,b,s,d] of [[10,12,'calculated',-2],[0,0,'calculated',0],[0,8,'calculated',-8],[null,0,'input_not_reported',null],[undefined,5,'source_unverified',null],[1.1,4,'input_outside_range',null],[8,-4,'negative_input_not_used',null]])assert.deepEqual(calc(a,b),{status:s,difference:d});
const route=(v,q)=>'#'+v+'?'+new URLSearchParams(q).toString(),ready=(p,v)=>p.locator('#content[data-ready="'+v+'"]').waitFor({timeout:45000});
const sourceKey={source:'hospital'},limit='Net patient revenue less reported total operating expenses is a simple comparison of two lines from the same historical report. It is not reported net income, an operating margin, cash flow or a measure of current financial condition.';
const formats=['net_revenue','operating_expense','net_income'], coords=['G-3 line 3 column 1','G-3 line 4 column 1','G-3 line 29 column 1'];
const line=fields=>fields.map(v=>'"'+String(v??'').replaceAll('"','""')+'"').join(',');
(async()=>{
 const baseline={},hosted={};
 for(const [name,pin] of Object.entries(pins)){
  const [a,b]=await Promise.all([get(raw+name),get(live+name)]);assert.equal(a.status,200);assert.equal(b.status,200);assert.equal(git(a.body),pin);
  baseline[name]=a.body;hosted[name]=git(b.body);
 }
 const changed=Buffer.from(transform(baseline[js].toString())),stamp=sha(changed).slice(0,16),baseStamp=sha(baseline[js]).slice(0,16);
 const newHTML=Buffer.from(baseline[html].toString().replace('product.js?v='+baseStamp,'product.js?v='+stamp));assert(!newHTML.equals(baseline[html]));new vm.Script(changed.toString());
 console.log('PINS '+JSON.stringify({js:git(changed),html:git(newHTML),stamp,hosted}));
 const re=await get(live+statementPath);assert.equal(re.status,200);assert.equal(sha(re.body),statementPin);
 const pack=JSON.parse(re.body);assert.equal(pack.records.length,3561);
 const r=[-1,1,0].map(mode=>pack.records.find(([id,v])=>{
  if(!/^[0-9]{6}$/.test(id[1]))return false;
  if(mode===0)return v[18]===null&&Number.isSafeInteger(v[19])&&Number.isSafeInteger(v[20]);
  return v[18]>=0&&v[19]>=0&&v[18]!==null&&v[19]!==null&&Number.isSafeInteger(v[20])&&Math.sign(v[18]-v[19])===mode&&v[18]-v[19]!==v[20]
 }));
 if(!r[2])r[2]=pack.records.find(([id,v])=>/^\d{6}$/.test(id[1])&&(v[18]===null||v[19]===null));
 assert(r.every(Boolean));
 console.log('SOURCE '+JSON.stringify(r.map(([k,v])=>[k,v.slice(18,21)])));
 const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE,headless:true});
 async function session(w,{edit=true,corrupt=false}={}){
  const c=await browser.newContext({viewport:{width:w,height:920},acceptDownloads:true}),p=await c.newPage(),errors=[],fault=[];
  p.on('pageerror',e=>errors.push(e.message));
  await c.route(local+'**',async r=>{
   let path=new URL(r.request().url()).pathname.slice('/FacilitySignal/'.length);if(path==='product/')path=html;
   const a=edit&&path===js?changed:edit&&path===html?newHTML:baseline[path];
   const allowed=/^web\/(?:market-summary\.json$|market-boundaries\.json$|public-directory\/|cms-qcor-hospital\/|hcris-capacity\/hospital\.json$|cms-hospital-fy2024\/property-periods\.json$|cms-hospital-fiscal-detail\/statement\.json$)/.test(path);
   let response=a?{status:200,body:a}:allowed?await get(live+path):{status:404,body:''};
   if(corrupt&&path===statementPath){fault.push(path);response={status:200,body:'{}'};}
   if(!a&&!allowed)console.log('UNHANDLED '+path);
   return r.fulfill({status:response.status,body:response.body,contentType:path.endsWith('.js')?'text/javascript':path.endsWith('.css')?'text/css':path.endsWith('.json')?'application/json':'text/html'});
  });
  const at=local+'product/?utm_source=local-review';
  try{
   for(const [identity,v] of (edit&&!corrupt?r:r.slice(0,1))){
    const [report,ccn,state,begin,end]=identity,base={...sourceKey,state,ccn,report},hash=route('historical-report',base);
    await p.goto(at+hash,{waitUntil:'domcontentloaded'});await ready(p,'historical-report');
    const sec=p.locator('#public-hospital-operating-context');
    if(!edit){assert.equal(await sec.count(),0);return;}
    const [nr,exp,inc]=v.slice(18,21),missing=[nr,exp].includes(null),diff=missing?null:nr-exp;
    const vals=await sec.locator('dd').allTextContents();
    assert.equal(vals[0],corrupt||missing?'Not calculable':num(diff));
    assert.equal(vals[1],corrupt?'Source could not be verified':missing?'At least one input was not reported':'Calculated from both reported lines');
    for(let i=0;i<formats.length;i++){
     const x=sec.locator('[data-operating-input="'+formats[i]+'"]');
     assert.match(await x.innerText(),new RegExp(coords[i]));assert.equal(await x.locator('p').first().textContent(),corrupt?'Source not verified':num(v[i+18]));
     assert.equal(await x.locator('a').count(),corrupt?0:1);
    }
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);
    if(corrupt){assert.equal(fault.length,1);assert.ok(await sec.getByRole('button').isDisabled());continue;}
    const links=formats.map(measure=>route('cost-evidence',{...base,measure,edition:capPin+'.'+amtPin+'.'+statementPin}));
    assert.deepEqual(await sec.locator('ul a').evaluateAll(a=>a.map(x=>x.getAttribute('href'))),links);
    assert.ok(await sec.locator('ul a').evaluateAll(a=>a.every(x=>{const q=x.getBoundingClientRect();return q.left>=0&&q.right<=innerWidth+1&&q.width>0})));
    if(w===390||w===1440){
     const [dl]=await Promise.all([p.waitForEvent('download'),sec.getByRole('button',{name:'Download revenue and expense context (CSV)'}).click()]);
     const out=[];for await(const b of await dl.createReadStream())out.push(b);
     const lines=Buffer.concat(out).toString().trim().split('\r\n');assert.equal(lines.length,2);
     const u=local+'product/';
     assert.equal(lines[1],line(['CMS-2552-10',state,ccn,report,begin,end,nr,coords[0],u+links[0],exp,coords[1],u+links[1],diff,missing?'input_not_reported':'calculated',inc,coords[2],u+links[2],pack.puf,statementPin,u+hash,limit]));
     assert.ok(!lines[1].includes('utm_source'));
     await sec.locator('[data-operating-input="net_revenue"] a').press('Enter');await ready(p,'cost-evidence');
     assert.equal(p.url(),at+links[0]);assert.match(await p.locator('#content').innerText(),/G-3 line 3 column 1/);
     await p.reload();await ready(p,'cost-evidence');await p.goBack();await ready(p,'historical-report');assert.equal(p.url(),at+hash);
     await p.goForward();await ready(p,'cost-evidence');assert.equal(p.url(),at+links[0]);
    }
   }
   assert.deepEqual(errors,[]);console.log('PASS '+w+(corrupt?' corrupt statement':''));
  }finally{await c.close();}
 }
 try{await session(390,{edit:false});for(const w of [360,390,768,1024,1440,1920,2560,3440])await session(w);await session(390,{corrupt:true});}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
