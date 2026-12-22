const BASE="e8db9e38ba55e48f4c3df183e2eaece995c5f0ad",edits=[["async function historicalReport(p,signal,epoch,routeHash){","function hospitalSiblingStatements(r,x,items,evidence){\n if(items.length<2)return null;\n const ids=[\"net_revenue\",\"operating_expense\",\"net_income\"];\n const indices=ids.map(id=>fiscalMeasures.findIndex(v=>v[0]===id));\n const scope=\"Amounts are reported on separate historical CMS-2552-10 filings. Different periods are not comparable totals. Values are not annualized, combined or used to infer current financial condition.\";\n const box=panel(\"Reported amounts across retained filings\",node(\"p\",\"small\",scope));box.id=\"hospital-sibling-statements\";\n const records=[...items].sort((a,b)=>a.period_begin.localeCompare(b.period_begin)||a.period_end.localeCompare(b.period_end)||a.report_key.localeCompare(b.report_key)).map(report=>{\n  const v=evidence?hospitalAmountsFor(evidence,r,report):[];\n  return {report,lines:indices.map((i,k)=>({value:v[i],id:ids[k],label:fiscalMeasures[i][1],cell:hospitalCoordinate(i)}))};\n });\n if(records.some(y=>y.lines.some(a=>a.value===undefined)))return add(box,node(\"p\",\"notice\",\"The source statement could not be verified. No amounts or statement links are shown.\"));\n const href=y=>route(\"historical-report\",{source:\"hospital\",state:r.state,ccn:r.ccn,report:y.report_key});\n const view=(y,a)=>link(a.value===null?\"Not reported\":showHospitalAmount(a.value),publicAccountingEvidenceHref(r,y,a.id));\n const table=namedTable(\"hospital-sibling-statement-table\",\"Reported patient revenue, expenses and net income by filing\",\n  [\"Report key\",\"Fiscal dates (inclusive days)\",...indices.map(i=>fiscalMeasures[i][1]+\" (USD)\")],records.map(({report:y,lines})=>[\n   link(y.report_key,href(y)),y.period_begin+\" to \"+y.period_end+\" (\"+n(hospitalFiscalDuration(y.period_begin,y.period_end))+\" days)\",...lines.map(a=>view(y,a))\n ]));\n const dl=button(\"Export reported filing amounts CSV\",()=>{\n  const absolute=h=>new URL(h,location.origin+location.pathname).href,{pin}=fiscalSource(indices[0]);\n  csv(\"facilitysignal-hospital-\"+x.report_key+\"-reported-filing-amounts.csv\",[\n   [\"form\",\"state\",\"ccn\",\"report_key\",\"period_begin\",\"period_end\",\"inclusive_days\",\"metric\",\"reported_usd\",\"status\",\"worksheet\",\"evidence_url\",\"report_url\",\"statement_projection_sha256\",\"scope\"],\n   ...records.flatMap(({report:y,lines})=>lines.map(a=>[\"CMS-2552-10\",r.state,r.ccn,y.report_key,y.period_begin,y.period_end,hospitalFiscalDuration(y.period_begin,y.period_end),a.id,a.value,a.value===null?\"not_reported\":\"reported\",a.cell,absolute(publicAccountingEvidenceHref(r,y,a.id)),absolute(href(y)),pin.sha,scope]))\n  ]);\n },\"secondary\");\n return add(box,table,add(controls(),dl));\n}\nasync function historicalReport(p,signal,epoch,routeHash){"],["app.append(hospitalOperatingContext(r,x,findings));await appendHospitalPeriodSurveys","const statements=hospitalSiblingStatements(r,x,reportRows(reports,r),findings);if(statements)app.append(statements);app.append(hospitalOperatingContext(r,x,findings));await appendHospitalPeriodSurveys"]];
const {chromium}=require(process.env.PLAYWRIGHT_MODULE),assert=require('node:assert/strict'),{createHash}=require('node:crypto'),vm=require('node:vm');
const live='https://jeremyhennessy.github.io/FacilitySignal/',raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+BASE+'/',local='http://localhost:8350/FacilitySignal/';
const js='product/product.js',html='product/index.html',cp='web/hcris-capacity/hospital.json',pin='48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5';
const pins={[js]:'52291cc18bb1385cbc2940f6ce0d176aba8017e3',[html]:'140cf9e58c72c53d340bfbdde74466a1bb3f379c','product/client.css':'6ec2c98a0454dfa35c7701c5da40596e30de67ce','product/product.css':'8d928d6f977fd942e991ef088c6884f85d0d84f0'};
const sha=b=>createHash('sha256').update(b).digest('hex'),git=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const mem=new Map();function get(u){if(!mem.has(u))mem.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(25000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return mem.get(u);}

const statement='web/cms-hospital-fiscal-detail/statement.json',sp='6a4aacb73dfd4fb9e1e4c7036869fc4e56b7981206c2ab7bafc38a98993a1b36';
const at=local+'product/?utm_source=review',route=x=>'#historical-report?'+new URLSearchParams({source:'hospital',state:x.state,ccn:x.ccn,report:x.report_key});
const ready=p=>p.locator('#content[data-ready="historical-report"]').waitFor({timeout:45000});
const fmt=v=>v===null?'Not reported':(v<0?'−':'')+'$'+Math.abs(v).toLocaleString('en-US');
const ids=['net_revenue','operating_expense','net_income'];
(async()=>{
 const baseline={},hosted={};for(const [name,id] of Object.entries(pins)){const [a,b]=await Promise.all([get(raw+name),get(live+name)]);assert.equal(a.status,200);assert.equal(b.status,200);assert.equal(git(a.body),id);baseline[name]=a.body;hosted[name]=git(b.body)}
 let s=baseline[js].toString();for(const [a,b] of edits){assert.equal(s.split(a).length,2);s=s.replace(a,b)}new vm.Script(s);
 const candidate=Buffer.from(s),stamp=sha(candidate).slice(0,16),newHTML=Buffer.from(baseline[html].toString().replace('product.js?v='+sha(baseline[js]).slice(0,16),'product.js?v='+stamp));assert(!newHTML.equals(baseline[html]));
 console.log('PINS '+JSON.stringify({js:git(candidate),html:git(newHTML),stamp,hosted}));
 const r=await get(live+cp);assert.equal(sha(r.body),pin);const records=JSON.parse(r.body).records;

 const sr=await get(live+statement);assert.equal(sha(sr.body),sp);
 const values=new Map(JSON.parse(sr.body).records.map(([k,v])=>[k[0],{k,v:v.slice(18,21)}]));
 const groups=Object.groupBy(records,v=>v.state+':'+v.ccn),list=Object.values(groups).filter(v=>v.length>1);
 const gA=groups['CA:050855'],gB=list.find(g=>g.some(x=>values.get(x.report_key).v.includes(null)));
 const gs=[gA,gB,groups['MA:220024']];assert(gs.every(Boolean)&&gA.length===2);
 const cases=gs.map(g=>g[0]);console.log('CASES '+JSON.stringify(gs.map(g=>g.map(x=>[x.state,x.ccn,x.report_key,...values.get(x.report_key).v]))));
 const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE,headless:true});
 async function check(w,opts={}){
  const c=await browser.newContext({viewport:{width:w,height:920},acceptDownloads:true}),p=await c.newPage(),errs=[],fault=[];
  p.on('pageerror',e=>errs.push(e.message));
  await c.route(local+'**',async q=>{
   let path=new URL(q.request().url()).pathname.slice('/FacilitySignal/'.length);if(path==='product/')path=html;
   const body=!opts.base&&path===js?candidate:!opts.base&&path===html?newHTML:baseline[path];
   const allow=/^web\/(?:market-summary\.json$|market-boundaries\.json$|public-directory\/|cms-qcor-hospital\/|hcris-capacity\/hospital\.json$|cms-hospital-fy2024\/property-periods\.json$|cms-hospital-fiscal-detail\/statement\.json$)/.test(path);
   let resp=body?{status:200,body}:allow?await get(live+path):{status:404,body:''};
   if(opts.corrupt&&path===statement){fault.push(path);resp={status:200,body:'{}'}}
   return q.fulfill({status:resp.status,body:resp.body,contentType:path.endsWith('.js')?'text/javascript':path.endsWith('.css')?'text/css':path.endsWith('.json')?'application/json':'text/html'});
  });

  try{
   for(const x of opts.deep?cases:cases.slice(0,1)){
    await p.goto(at+route(x),{waitUntil:'domcontentloaded'});await ready(p);
    const sec=p.locator('#hospital-sibling-statements'),rows=sec.locator('tbody tr');
    if(opts.base){assert.equal(await sec.count(),0);return;}
    if(opts.corrupt){assert.match(await sec.innerText(),/could not be verified/);assert.equal(await sec.locator('a, button').count(),0);assert.equal(fault.length,1);return;}
    const peers=[...groups[x.state+':'+x.ccn]].sort((a,b)=>a.period_begin.localeCompare(b.period_begin)||a.period_end.localeCompare(b.period_end)||a.report_key.localeCompare(b.report_key));
    if(peers.length<2){assert.equal(await sec.count(),0);continue}
    assert.equal(await rows.count(),peers.length);
    for(let i=0;i<peers.length;i++){
     const peer=peers[i],o=values.get(peer.report_key);assert.deepEqual(o.k,[peer.report_key,peer.ccn,peer.state,peer.period_begin,peer.period_end]);const td=await rows.nth(i).locator('td').allTextContents();assert.equal(td[0],peer.report_key);assert.deepEqual(td.slice(2),o.v.map(fmt));
     for(let j=0;j<3;j++){const href=await rows.nth(i).locator('td').nth(j+2).locator('a').getAttribute('href');const pms=new URLSearchParams(href.split('?')[1]);assert.equal(pms.get('report'),peer.report_key);assert.equal(pms.get('measure'),ids[j]);assert(pms.get('edition').endsWith(sp));}
    }
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);
    if(opts.deep){
     const [dl]=await Promise.all([p.waitForEvent('download'),sec.getByRole('button',{name:'Export reported filing amounts CSV',exact:true}).click()]);
     const buf=[];for await(const ch of await dl.createReadStream())buf.push(ch);const lines=Buffer.concat(buf).toString().trim().split(/\r?\n/);assert.equal(lines.length,1+3*peers.length);
     for(let i=0;i<peers.length;i++)for(let j=0;j<3;j++){
      const y=peers[i],v=values.get(y.report_key).v[j],f=lines[1+3*i+j].split('","');assert.equal(f[3],y.report_key);assert.equal(f[7],ids[j]);assert.equal(f[8],v===null?'':String(v));assert.equal(f[9],v===null?'not_reported':'reported');assert.equal(f[13],sp);assert(!f[11].includes('utm_source'));assert(f[11].includes('report='+y.report_key));
     }
     const a=rows.first().locator('td').nth(2).locator('a');await a.click();await p.locator('#content[data-ready="cost-evidence"]').waitFor({timeout:45000});assert.match(new URL(p.url()).hash,/measure=net_revenue/);await p.goBack();await ready(p);assert.equal(new URL(p.url()).hash,route(x));
    }
   }
   assert.deepEqual(errs,[]);console.log('PASS '+w+(opts.deep?' full':''));
  }finally{await c.close()}
 }
 try{const widths=[360,390,768,1024,1440,1920,2560,3440];for(let i=0;i<widths.length;i+=2)await Promise.all(widths.slice(i,i+2).map(w=>check(w,{deep:w===390||w===1440})));await check(390,{base:true});await check(390,{corrupt:true});}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

