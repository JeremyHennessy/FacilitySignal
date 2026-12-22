const BASE="803f112bf3e4be094bfc6eda4b6deac2cc3b53bf",pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"cb35fc039b0256054dc2cf8ce95bd2ed09c1a9ab","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"a3191c75b53ac533ffe3d3681b753b00d2ab6a82"};
function transform(src){const rep=(s,a,b)=>{if(s.split(a).length!==2)throw Error("Missing unique transform anchor");return s.replace(a,()=>b)};return rep(rep(src," let matches;try{matches=reportRows(await historicalReports(\"hospital\",signal),{ccn,state}).filter(x=>x.period_begin<=row[2]&&row[2]<=x.period_end)}"," let reports;try{reports=reportRows(await historicalReports(\"hospital\",signal),{ccn,state})}")," if(matches.length!==1){status.textContent=\"No verified matching fiscal period is retained in this selected FY2024 public cost-report edition. This is not evidence that no report was filed.\";sec.dataset.state=\"no_match\";return}"," const matches=reports.filter(x=>x.period_begin<=row[2]&&row[2]<=x.period_end);\n if(matches.length>1){status.textContent=\"More than one retained fiscal period contains this reported survey date. No single match can be verified.\";sec.dataset.state=\"ambiguous\";return}\n if(!matches.length){\n  status.textContent=\"No verified matching fiscal period is retained in this selected FY2024 public cost-report edition. This is not evidence that no report was filed.\";sec.dataset.state=\"no_match\";\n  const previous=reports.filter(x=>x.period_end<row[2]).sort((a,b)=>b.period_end.localeCompare(a.period_end));\n  const following=reports.filter(x=>x.period_begin>row[2]).sort((a,b)=>a.period_begin.localeCompare(b.period_begin));\n  const sides=[[\"Closest earlier\",previous,\"period_end\"],[\"Closest later\",following,\"period_begin\"]];\n  if(reports.length){\n   sec.append(node(\"p\",\"small\",\"These are reporting periods for the same hospital, outside the reported survey date (\"+row[2]+\"). They are not matches and do not establish when the report was filed.\"));\n   const list=node(\"ul\");\n   for(const [label,side,field] of sides){\n    const nearest=side[0];if(!nearest){list.append(node(\"li\",\"small\",label+\": not retained in this edition.\"));continue}\n    const item=node(\"li\"),ties=side.filter(x=>x[field]===nearest[field]).sort((a,b)=>String(a.report_key).localeCompare(String(b.report_key)));\n    item.append(node(\"p\",\"small\",label+(ties.length>1?\" (tied dates)\":\"\")));\n    for(const x of ties){const entry=node(\"p\",\"small\",x.period_begin+\" to \"+x.period_end+\" \");entry.append(link(\"Open cost report \"+x.report_key+\" (outside survey date)\",route(\"historical-report\",{source:\"hospital\",state,ccn,report:x.report_key})));item.append(entry)}\n    list.append(item);\n   }\n   sec.append(list);\n  }else sec.append(node(\"p\",\"small\",\"No reporting periods for this exact hospital are retained in the selected edition.\"));\n  return;\n }");}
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
    const hit=dated.find(x=>reports.some(y=>y.period_begin<=x[2]&&x[2]<=y.period_end)), miss=dated.find(x=>reports.every(y=>prefix==="MA"?x[2]<y.period_begin:x[2]>y.period_end));
    if(hit&&miss){fixtures.push({state:prefix,ccn,bucket,hit,miss,reports,report:reports.find(y=>y.period_begin<=hit[2]&&hit[2]<=y.period_end)});break}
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
   for(const [i,{state,ccn,hit,miss,report,reports}] of fixtures.entries()){
    if(i>0&&(!edit||corrupt||![390,1440].includes(width)))break;
    const params={ccn,state,ordinal:hit[0]},url=address+q('hospital-finding',params),before=requests.length;
    await p.goto(url,{waitUntil:'domcontentloaded'});await ready(p,'hospital-finding');
    assert.equal(requests.length,before);
    if(!edit){await p.goto(address+q('hospital-finding',{ccn,state,ordinal:miss[0],period_context:'1'}));await p.locator('#hospital-finding-fiscal-context[data-state="no_match"]').waitFor();assert.equal(await panel.getByRole('link').count(),0);return}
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
     assert.match(await panel.innerText(),/not evidence that no report was filed/);
     assert.match(await panel.innerText(),/are not matches/);
     const ends=reports.map(x=>x.period_end).filter(x=>x<miss[2]).sort(), begins=reports.map(x=>x.period_begin).filter(x=>x>miss[2]).sort();
     const nearby=[...reports.filter(x=>x.period_end===ends.at(-1)),...reports.filter(x=>x.period_begin===begins.at(0))];
     assert.ok(nearby.length>0);assert.equal(state==='MA'?begins.length>0:ends.length>0,true);assert.equal(await panel.getByRole('link').count(),nearby.length);assert.equal(await panel.getByRole('button').count(),0);
     for(const candidate of nearby){
      const reportLink=panel.getByRole('link',{name:'Open cost report '+candidate.report_key+' (outside survey date)',exact:true});
      assert.match(await reportLink.locator('..').innerText(),new RegExp(candidate.period_begin+' to '+candidate.period_end));
      const exact=q('historical-report',{source:'hospital',state,ccn,report:candidate.report_key});
      assert.equal(await reportLink.getAttribute('href'),exact);
      await reportLink.press('Enter');await ready(p,'historical-report');assert.equal(p.url(),address+exact);
      await p.goBack();await p.locator('#hospital-finding-fiscal-context[data-state="no_match"]').waitFor();
     }
     assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true);
    }
   }
   assert.deepEqual(errors,[]);console.log('PASS '+width+(corrupt?' corrupt fiscal digest':''));
  }finally{await ctx.close()}
 }
 try{await run(390,false);for(const w of [360,390,768,1024,1440,1920,2560,3440])await run(w,true);await run(390,true,true);console.log('PASS corrupt fiscal digest')}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
