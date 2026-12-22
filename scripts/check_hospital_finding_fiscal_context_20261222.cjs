const BASE="f7128fbdadb71a61841c64d2341db423e725f5f2",pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"d8d724141d8233979f2dfc9f583240b721eceb8d","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"54e40c2f28ff0aa671830bf1d2d71b4a094f0af2"};
const helper="async function hospitalFindingPeriodContext(ccn,state,row,manifest,signal,epoch){\n const title=\"Hospital fiscal period on this reported survey date\",sec=panel(title,node(\"p\",\"small\",\"Matched by exact hospital CCN and state, and only when the reported survey date falls within an admitted fiscal period. This does not link a finding to an expense, condition, or present compliance.\"));\n sec.id=\"hospital-finding-fiscal-context\";const status=node(\"p\",\"notice\",\"Checking the published historical cost-report periods…\");status.setAttribute(\"role\",\"status\");sec.append(status);app.append(sec);\n let matches;try{matches=reportRows(await historicalReports(\"hospital\",signal),{ccn,state}).filter(x=>x.period_begin<=row[2]&&row[2]<=x.period_end)}catch(e){signal.throwIfAborted();if(epoch===serial){status.textContent=\"The published hospital fiscal evidence could not be verified. The source finding above is unchanged.\";sec.dataset.state=\"unavailable\"}return}\n if(epoch!==serial||signal.aborted)return;\n if(matches.length!==1){status.textContent=\"No verified matching fiscal period is retained in this selected FY2024 public cost-report edition. This is not evidence that no report was filed.\";sec.dataset.state=\"no_match\";return}\n const x=matches[0],url=route(\"historical-report\",{source:\"hospital\",state,ccn,report:x.report_key}),finding=route(\"hospital-finding\",{ccn,state,ordinal:row[0],period_context:\"1\"});\n status.textContent=\"One matching retained fiscal period for the same hospital.\";sec.dataset.state=\"matched\";\n sec.append(facts([[\"Exact cost-report key\",x.report_key],[\"Reported fiscal period\",x.period_begin+\" to \"+x.period_end],[\"Reported survey date\",row[2]]]),add(controls(),link(\"Open exact cost report \"+x.report_key,url,\"button secondary\"),button(\"Download source and report link (CSV)\",()=>{\n  const base=location.origin+location.pathname;\n  csv(\"facilitysignal-survey-fiscal-period-\"+state+\"-\"+ccn+\"-\"+row[0]+\".csv\",[[\"reported_state\",\"reported_ccn\",\"survey_source\",\"survey_source_edition_sha256\",\"survey_source_capture\",\"survey_source_ordinal\",\"reported_survey_event\",\"reported_survey_date\",\"report_cohort_sha256\",\"report_key\",\"period_begin\",\"period_end\",\"exact_finding_url\",\"exact_report_url\"],[state,ccn,\"FS-020\",hospitalQcorSource,manifest.source.source_capture,row[0],row[1],row[2],historicalPins.hospital.payload,x.report_key,x.period_begin,x.period_end,new URL(finding,base).href,new URL(url,base).href]]);\n },\"secondary\")));\n}\n",append="\n if(candidates.length===1&&candidates[0]===\"hospital\"&&fiscalDate(row[2])){\n  const current=new URLSearchParams(location.hash.slice(location.hash.indexOf(\"?\")+1));\n  if(current.getAll(\"period_context\").length===1&&current.get(\"period_context\")===\"1\")await hospitalFindingPeriodContext(ccn,state,row,m,signal,epoch);\n  else{current.set(\"period_context\",\"1\");finding.append(add(controls(),link(\"Check the matching hospital fiscal period\",\"#hospital-finding?\"+current.toString(),\"button secondary\")))}\n }\n";
function transform(src){
 const start="async function hospitalFindingDetail(p,signal,epoch){",end='const emtalaPin="';
 const a=src.indexOf(start),b=src.indexOf(end,a);if(a<0||b<=a)throw Error("Unexpected finding extent");
 const seg=src.slice(a,b),anchor=' finding.id="hospital-finding-record";',close='\n}\n\n';
 if(seg.split(anchor).length!==2||!seg.endsWith(close))throw Error("Unexpected finding anchor");
 return src.slice(0,a)+helper+seg.slice(0,-close.length)+append+close+src.slice(b);
}

const {chromium}=require(process.env.PLAYWRIGHT_MODULE),assert=require('node:assert/strict'),{createHash}=require('node:crypto'),vm=require('node:vm');
const host='https://jeremyhennessy.github.io/FacilitySignal/',raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+BASE+'/',origin='http://localhost:8139/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'),git=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const mem=new Map(), fetcher=u=>{if(!mem.has(u))mem.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(30000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return mem.get(u)};
const packPath='web/hcris-capacity/hospital.json', fiscal='48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5', qcor='0827c681005f3fe61b5e46f6448c3128456b5a7b25b0318738ab764d418c4eec';
const q=(v,p)=>'#'+v+'?'+new URLSearchParams(p); const ready=(p,s)=>p.locator('#content[data-ready="'+s+'"]').waitFor({timeout:50000});
const quote=x=>'"'+String(x).replaceAll('"','""')+'"';
const js='product/product.js',html='product/index.html';
async function sealed(path,pin){
 const res=await fetcher(host+path);assert.equal(res.status,200);assert.equal(sha(res.body),pin,path);return JSON.parse(res.body);
}
(async()=>{
 const baseline={},hosted={};
 for(const [path,pin] of Object.entries(pins)){
  const [a,b]=await Promise.all([fetcher(raw+path),fetcher(host+path)]);assert.equal(a.status,200);assert.equal(b.status,200);assert.equal(git(a.body),pin);baseline[path]=a.body;hosted[path]=git(b.body);
 }
 const changed=Buffer.from(transform(baseline[js].toString())),stamp=sha(changed).slice(0,16),baseStamp=sha(baseline[js]).slice(0,16);
 const newHTML=Buffer.from(baseline[html].toString().replace('product.js?v='+baseStamp,'product.js?v='+stamp));assert(!newHTML.equals(baseline[html])); new vm.Script(changed.toString());
 console.log('PINS '+JSON.stringify({js:git(changed),html:git(newHTML),stamp,baseStamp,hosted}));
 const qroot='web/cms-qcor-hospital/',m=await sealed(qroot+'manifest.json','abf49ff108e06e7444fe8184d7137586866ee6e8f75e9a91a8f418a8cdfb149d');
 const pack=await sealed(packPath,fiscal); assert.equal(pack.records.length,3561);assert.equal(m.source.source_sha256,qcor);
 const fixtures=[];
 for(const prefix of ['AZ','MA']){
  const chunks=await Promise.all(Object.entries(m.shards).filter(([k])=>k.startsWith(prefix+'-')).map(async ([k,v])=>[k,await sealed(qroot+'shards/'+k+'.json',v.sha256)]));
  for(const [bucket,ch] of chunks){
   for(const [ccn,record] of Object.entries(ch.records)){
    if(record.directory_sources.join()!=='hospital')continue;
    const reports=pack.records.filter(x=>x.state===prefix&&x.ccn===ccn).sort((a,b)=>a.period_begin.localeCompare(b.period_begin));
    if(!reports.length||reports.some((x,j)=>j>0&&reports[j-1].period_end>=x.period_begin))continue;
    const dated=record.rows.filter(x=>/^\d{4}-\d\d-\d\d$/.test(x[2])&&new Date(x[2]).toISOString().startsWith(x[2]));
    const hit=dated.find(x=>reports.some(y=>y.period_begin<=x[2]&&x[2]<=y.period_end)), miss=dated.find(x=>reports.every(y=>x[2]<y.period_begin||x[2]>y.period_end));
    if(hit&&miss){fixtures.push({state:prefix,ccn,bucket,hit,miss,report:reports.find(y=>y.period_begin<=hit[2]&&hit[2]<=y.period_end)});break}
   }
   if(fixtures.at(-1)?.state===prefix)break;
  }
 }
 assert.equal(fixtures.length,2);
 console.log('SOURCE '+JSON.stringify(fixtures.map(({state,ccn,bucket,hit,miss,report})=>[state,ccn,bucket,hit.slice(0,3),miss.slice(0,3),report.report_key,report.period_begin,report.period_end])));
 const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE,headless:true});
 async function run(width,edit,corrupt=false){
  const ctx=await browser.newContext({viewport:{width,height:900},acceptDownloads:true}),p=await ctx.newPage(),errors=[],requests=[];
  p.on('pageerror',e=>errors.push(e.message));
  await ctx.route(origin+'**',async r=>{
   let name=new URL(r.request().url()).pathname.slice('/FacilitySignal/'.length);if(name==='product/')name=html;
   const local=edit&&name===js?changed:edit&&name===html?newHTML:baseline[name];
   if(name===packPath)requests.push(name);
   const a=local?{status:200,body:local}:name===packPath&&corrupt?{status:200,body:'{}'}:name.startsWith('web/')?await fetcher(host+name):{status:404,body:''};
   return r.fulfill({status:a.status,body:a.body,contentType:name.endsWith('.js')?'text/javascript':name.endsWith('.css')?'text/css':name.endsWith('.json')?'application/json':'text/html'});
  });
  const address=origin+'product/?utm_source=local-candidate-check';
  const panel=p.locator('#hospital-finding-fiscal-context');
  const show=p.getByRole('link',{name:'Check the matching hospital fiscal period',exact:true});
  try{
   for(const [i,{state,ccn,hit,miss,report}] of fixtures.entries()){
    if(i>0&&(!edit||corrupt||![390,1440].includes(width)))break;
    const params={ccn,state,ordinal:hit[0]},url=address+q('hospital-finding',params),before=requests.length;
    await p.goto(url,{waitUntil:'domcontentloaded'});await ready(p,'hospital-finding');
    assert.equal(requests.length,before);
    if(!edit){assert.equal(await show.count(),0);return}
    await show.press('Enter');
    const scoped=q('hospital-finding',{...params,period_context:'1'});
    await p.waitForURL(address+scoped);
    await panel.locator('h2').waitFor();
    if(corrupt){
     await p.locator('#hospital-finding-fiscal-context[data-state="unavailable"]').waitFor();
     assert.match(await panel.innerText(),/could not be verified/);assert.equal(await panel.getByRole('link').count(),0);assert.equal(await panel.getByRole('button').count(),0);
     assert.match(await p.locator('#hospital-finding-record').innerText(),new RegExp(hit[1]));return;
    }
    await p.locator('#hospital-finding-fiscal-context[data-state="matched"]').waitFor();
    assert.match(await panel.innerText(),new RegExp(report.period_begin+' to '+report.period_end));assert.match(await panel.innerText(),new RegExp(hit[2]));
    const exact=panel.getByRole('link',{name:'Open exact cost report '+report.report_key,exact:true}), href=q('historical-report',{source:'hospital',state,ccn,report:report.report_key});
    assert.equal(await exact.getAttribute('href'),href);
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true);
    if([390,1440].includes(width)){
     const [dl]=await Promise.all([p.waitForEvent('download'),panel.getByRole('button',{name:'Download source and report link (CSV)'}).click()]);
     const chunks=[];for await(const ch of await dl.createReadStream())chunks.push(ch);
     const lines=Buffer.concat(chunks).toString().trim().split('\r\n');
     assert.equal(lines.length,2);
     assert.equal(lines[1],[state,ccn,'FS-020',qcor,m.source.source_capture,hit[0],hit[1],hit[2],fiscal,report.report_key,report.period_begin,report.period_end,origin+'product/'+scoped,origin+'product/'+href].map(quote).join(','));
     assert.ok(lines.every(l=>!l.includes('utm_source')));
     await exact.press('Enter');await ready(p,'historical-report');assert.equal(p.url(),address+href);
     await p.getByRole('heading',{name:'Historical cost report '+report.report_key,exact:true}).waitFor();
     await p.goBack();await p.locator('#hospital-finding-fiscal-context[data-state="matched"]').waitFor();assert.equal(p.url(),address+scoped);
     await p.reload();await p.locator('#hospital-finding-fiscal-context[data-state="matched"]').waitFor();
     await p.goForward();await ready(p,'historical-report');await p.goBack();await p.locator('#hospital-finding-fiscal-context[data-state="matched"]').waitFor();
     await p.goto(address+q('hospital-finding',{ccn,state,ordinal:miss[0],period_context:'1'}),{waitUntil:'domcontentloaded'});
     await p.locator('#hospital-finding-fiscal-context[data-state="no_match"]').waitFor();
     assert.match(await panel.innerText(),/not evidence that no report was filed/);assert.equal(await panel.getByRole('link').count(),0);
    }
   }
   assert.deepEqual(errors,[]);console.log('PASS '+width+(corrupt?' corrupt fiscal digest':''));
  }finally{await ctx.close()}
 }
 try{await run(390,false);for(const w of [360,390,768,1024,1440,1920,2560,3440])await run(w,true);await run(390,true,true);console.log('PASS corrupt fiscal digest')}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
