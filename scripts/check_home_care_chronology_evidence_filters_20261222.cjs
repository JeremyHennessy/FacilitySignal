const BASE="a544abf41055b458e58c85cf6b445cef80ca595a", pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"f0479e468b652e999c626561454f836e3da1603e","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"f6f3797b397d0d87ded9d7a8b7c8c96af2f400cc"};
function transform(src){
 const i=src.indexOf('function homeCareChronologyPanel(record,rows){'),j=src.indexOf('\nasync function compare(',i);
 if(i<0||j<=i)throw Error("unexpected brief range");
 let body=src.slice(i,j);
 function once(a,b){if(body.split(a).length!==2)throw Error("unexpected brief anchor "+a);body=body.replace(a,b)}
 once('function homeCareChronologyPanel(record,rows){\n const dated=homeCareChronologyRows(rows),days=new Map();',
 'function homeCareChronologyPanel(record,rows,scope,reportBack){\n const all=homeCareChronologyRows(rows),surveys=all.filter(x=>x[3]===homeCareBriefKinds[0]).length,notices=all.length-surveys;\n const dated=scope==="surveys"?all.filter(x=>x[3]===homeCareBriefKinds[0]):scope==="notices"?all.filter(x=>x[3]===homeCareBriefKinds[1]):all,days=new Map();');
 once(' const surveys=dated.filter(x=>x[3]===homeCareBriefKinds[0]).length,notices=dated.length-surveys;\n','');
 once(' if(!dated.length){sec.append(node("p","notice","No verified dated survey group or notice can be shown. Check the individual source results below."));return sec}',
 ' const filters=controls();filters.setAttribute("role","group");filters.setAttribute("aria-label","Dated evidence type");\n for(const [val,label] of [["all","All dated evidence"],["surveys","Survey groups only"],["notices","Public notices only"]]){\n  const choice=link(label,route("home-care-brief",{source:record.source,state:record.state,ccn:record.ccn,...(reportBack?{return:reportBack}:{}),...(val==="all"?{}:{chronology:val})}),"button "+(val===scope?"":"secondary"));\n  if(val===scope)choice.setAttribute("aria-current","true");filters.append(choice);\n }\n sec.append(filters);\n if(!dated.length){sec.append(node("p","notice",scope==="all"?"No verified dated survey group or notice can be shown. Check the individual source results below.":scope==="surveys"?"No verified dated survey group is available for this selection. Check the source status below.":"No verified dated public notice is available for this selection. Check the source status below."));return sec}');
 once(' const details=add(node("details"),node("summary",null,"Show "+n(days.size)+" reported "+(days.size===1?"date":"dates")+" (newest first)"));',
 ' const details=add(node("details"),node("summary",null,"Show "+n(days.size)+" reported "+(days.size===1?"date":"dates")+" (newest first)"));\n details.open=scope!=="all";');
 once('button("Download dated chronology (CSV)",()=>{','button(scope==="all"?"Download dated chronology (CSV)":scope==="surveys"?"Download dated survey groups (CSV)":"Download dated public notices (CSV)",()=>{');
 once('"facilitysignal-home-care-chronology-"+record.state+"-"+record.ccn+".csv"','"facilitysignal-home-care-chronology-"+record.state+"-"+record.ccn+(scope==="all"?"":"-"+scope)+".csv"');
 once(' const returnCount=q.getAll("return").length;\n need(returnCount<=1&&q.size===3+returnCount&&["source","state","ccn"].every(k=>q.getAll(k).length===1),"Ambiguous exact home care provider key");',
 ' const returnCount=q.getAll("return").length,scopeCount=q.getAll("chronology").length;\n need(returnCount<=1&&scopeCount<=1&&q.size===3+returnCount+scopeCount&&["source","state","ccn"].every(k=>q.getAll(k).length===1),"Ambiguous exact home care provider key");\n const scope=scopeCount?q.get("chronology"):"all";\n need(!scopeCount||["surveys","notices"].includes(scope),"Invalid dated evidence type");');
 once('homeCareChronologyPanel(record,rows),result','homeCareChronologyPanel({...record,source:p.source},rows,scope,reportBack),result');
 return src.slice(0,i)+body+src.slice(j);
}
const {chromium}=require(process.env.PLAYWRIGHT_MODULE),assert=require('node:assert/strict'),{createHash}=require('node:crypto'), vm=require('node:vm');
const HOST='https://jeremyhennessy.github.io/FacilitySignal/',RAW='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+BASE+'/',LOCAL='http://localhost:8134/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'),git=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const mem=new Map();function get(u){if(!mem.has(u))mem.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(25000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return mem.get(u);}
const cfg={
 'home-health':{view:'hha-regulatory',prefix:'cms-qcor-hha-factual',pin:'5f9b09fa60bec68d849215a0a2fd01cb89893220a4664b1e483079fa03cb2243',eligible:27,registryCandidate:28,registryOrdinal:29,registryLabel:'iqies_hha_registry_candidate',id:'FS-032'},
 hospice:{view:'hospice-regulatory',prefix:'cms-qcor-hospice',pin:'2c68f65cd425f22763d4ac5c652e702a12869124d00ca57058ac480e1dd895d3',eligible:28,registryCandidate:29,registryOrdinal:30,registryLabel:'iqies_hospice_registry_candidate',id:'FS-021'}
};
const fixture=[['home-health','MI','239074',3,2],['hospice','CA','051689',2,295],['hospice','AK','021500',4,null]];
const req=(v,p)=>'#'+v+'?'+new URLSearchParams(p).toString();
const date=s=>/^\d{4}-\d\d-\d\d$/.test(s)&&!Number.isNaN(Date.parse(s))&&new Date(s).toISOString().startsWith(s);
async function sealed(path,pin){
 const r=await get(HOST+'web/'+path);assert.equal(r.status,200,path);assert.equal(sha(r.body),pin,path);return JSON.parse(r.body);
}
async function expected([source,state,ccn,count,nt]){
 const c=cfg[source],m=await sealed(c.prefix+'/manifest.json',c.pin);
 const pack=await sealed(c.prefix+'/shards/'+state+'.json',m.shards[state].sha256);
 const cs=await sealed('cms-certification/manifest.json','08f95d8bd09de10ec3ddadae458892e91ffa4c5952e40ad68f0aa780c851cb6d');
 const bucket='iqies-'+String([...ccn].reduce((s,x)=>s+x.charCodeAt(0),0)%128).padStart(3,'0');
 const registry=(await sealed('cms-certification/shards/'+bucket+'.json',cs.shards[bucket].sha256)).records[ccn];
 assert.deepEqual(registry.directory_candidates[0].slice(0,3),[source,state,'same_state']);
 const nm=await sealed('cms-public-certification-notices/manifest.json','ba5a4841dd413564b90a82e3d41377dd16b889e58a75dfcb7430803a47ee5b9a');
 const notices=(await sealed('cms-public-certification-notices/shards/notices.json',nm.shards.notices.sha256)).rows;
 const groups=new Map();
 for(const a of pack.rows){
  if(a[c.eligible]!==true||a[1]!==state||a[4]!==ccn||a[11]!=='qualified'||!date(a[9])||!a[10])continue;
  const k=JSON.stringify([a[9],a[10],a[6]]);
  if(!groups.has(k))groups.set(k,[]);groups.get(k).push(a);
 }
 assert.equal(groups.size,count);
 const rows=[];
 for(const [k,values] of groups){
  const [d,event,reporter]=JSON.parse(k);
  const linked=values.every(x=>x[c.registryCandidate]===c.registryLabel&&x[c.registryOrdinal]===registry.record[0]);
  rows.push([source,state,ccn,'Reported survey group','exact_historical_group',c.id,pack.source_sha256,m.source.report_period,d,event,
   reporter+' · '+values.length+' retained observations'+(linked?' · same separately retained iQIES row '+registry.record[0]:''),
   req(c.view,{state,ccn,event,date:d,reporter,edition:pack.source_sha256})]);
 }
 const matching=notices.filter(a=>a[6]==='registry_and_directory_candidate'&&JSON.stringify(a[8])===JSON.stringify([source,state,ccn]));
 assert.deepEqual(matching.map(a=>a[0]),nt===null?[]:[nt]);
 for(const a of matching){
  assert.deepEqual(a[7],['iqies',registry.record[0],ccn,state]);
  rows.push([source,state,ccn,'Historical legal notice','exact_historical_row','FS-181',nm.source.source_sha256,nm.source.source_capture.slice(0,10),a[1],String(a[0]),a[4],req('public-notices',{row:a[0],state,edition:nm.source.source_sha256})]);
 }
 return rows.sort((a,b)=>b[8].localeCompare(a[8])||a[3].localeCompare(b[3])||a[9].localeCompare(b[9])||a[11].localeCompare(b[11]));
}
const js='product/product.js',html='product/index.html';
const ready=(p,s)=>p.locator('#content[data-ready="'+s+'"]').waitFor({timeout:45000});
const quote=x=>'"'+String(x).replaceAll('"','""')+'"';
(async()=>{
 const baseline={},hosted={};
 for(const [path,pin] of Object.entries(pins)){
  const [a,b]=await Promise.all([get(RAW+path),get(HOST+path)]);
  assert.equal(a.status,200);assert.equal(b.status,200);assert.equal(git(a.body),pin);
  baseline[path]=a.body;hosted[path]=git(b.body);
 }
 const changed=Buffer.from(transform(baseline[js].toString())),stamp=sha(changed).slice(0,16),baseStamp=sha(baseline[js]).slice(0,16);
 const newHTML=Buffer.from(baseline[html].toString().replace('product.js?v='+baseStamp,'product.js?v='+stamp));
 assert(!newHTML.equals(baseline[html]));new vm.Script(changed.toString());
 console.log('PINS '+JSON.stringify({js:git(changed),html:git(newHTML),stamp,hosted}));
 const results=await Promise.all(fixture.map(expected));
 console.log('SOURCE '+JSON.stringify(results.map(rows=>rows.map(x=>[x[2],x[3],x[8],x[9]]))));
 const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE,headless:true});

 async function run(width,edit,corrupt=false){
  const ctx=await browser.newContext({viewport:{width,height:900},acceptDownloads:true}),p=await ctx.newPage(),errors=[],fault=[];
  p.on('pageerror',e=>errors.push(e.message));
  await ctx.route(LOCAL+'**',async r=>{
   let name=new URL(r.request().url()).pathname.slice('/FacilitySignal/'.length);if(name==='product/')name=html;
   const a=edit&&name===js?changed:edit&&name===html?newHTML:baseline[name];
   const pass=/^web\/(?:baseline|cms-|directory|facilitysignal|delivery|nppes|public-directory|market-summary\.json|market-boundaries\.json)/.test(name);
   let d=a?{status:200,body:a}:pass?await get(HOST+name):{status:404,body:''};
   if(corrupt&&name==='web/cms-public-certification-notices/shards/notices.json'){fault.push(name);d={status:200,body:'{}'}}
   return r.fulfill({status:d.status,body:d.body,contentType:name.endsWith('.js')?'text/javascript':name.endsWith('.css')?'text/css':name.endsWith('.json')?'application/json':'text/html'});
  });
  const address=LOCAL+'product/?utm_source=local-review';
  const scopes=[['all','All dated evidence','Download dated chronology (CSV)',null],['surveys','Survey groups only','Download dated survey groups (CSV)','Reported survey group'],['notices','Public notices only','Download dated public notices (CSV)','Historical legal notice']];
  const section=p.locator('#home-care-dated-chronology');
  const reach=async()=>{await ready(p,'home-care-brief');await section.waitFor()};
  const active=label=>section.getByRole('link',{name:label,exact:true});
  async function verifyExport(root,label,rows,scope){
   const el=root.getByRole('button',{name:label,exact:true});
   if(!rows.length){assert.equal(await el.count(),0);return}
   const [dl]=await Promise.all([p.waitForEvent('download'),el.click()]);
   assert.ok(dl.suggestedFilename().endsWith(scope==='all'?'.csv':'-'+scope+'.csv'));
   const bytes=[];for await(const c of await dl.createReadStream())bytes.push(c);
   const lines=Buffer.concat(bytes).toString().trim().split('\r\n');assert.equal(lines.length,rows.length+1);
   assert.ok(lines[0].endsWith('"exact_evidence_url"'));
   assert.deepEqual(lines.slice(1),rows.map(r=>[...r.slice(0,-1),LOCAL+'product/'+r[11]].map(quote).join(',')));
   assert.ok(lines.every(l=>!l.includes('utm_source')));
  }
  try{
   for(let i=0;i<(edit&&!corrupt?fixture.length:1);i++){
    const [source,state,ccn]=fixture[i], params={source,state,ccn}, url=address+req('home-care-brief',params);
    await p.goto(url,{waitUntil:'domcontentloaded'});await reach();
    if(!edit){assert.equal(await section.getByRole('group',{name:'Dated evidence type'}).count(),0);return}
    const all=results[i].filter(r=>!corrupt||r[3]==='Reported survey group');
    for(const [mode,label,dl,kind] of scopes){
     if(mode!=='all'){await active(label).press('Enter');await p.waitForURL(address+req('home-care-brief',{...params,chronology:mode}));await reach();}
     await section.locator('a[aria-current="true"]').filter({hasText:label}).waitFor({timeout:40000});assert.equal(await active(label).getAttribute('aria-current'),'true');
     const rows=kind?all.filter(r=>r[3]===kind):all;
     if(rows.length&&mode==='all')await section.locator('summary').press('Enter');
     assert.deepEqual(await section.locator('ul a').evaluateAll(a=>a.map(x=>x.getAttribute('href'))),rows.map(r=>r[11]));
     assert.equal(await section.locator('a').evaluateAll(a=>a.every(x=>{const b=x.getBoundingClientRect();return b.left>=0&&b.right<=innerWidth+1&&b.width>0})),true);
     assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);
     assert.equal(await p.getByRole('button',{name:'Download source-linked regulatory brief',exact:true}).count(),1);
     if(!rows.length)assert.match(await section.innerText(),/No verified dated/);
     if((width===390||width===1440)&&!corrupt){
      await verifyExport(section,dl,rows,mode);
      if(mode!=='all'&&rows.length){
       await p.reload();await reach();await section.locator('a[aria-current="true"]').filter({hasText:label}).waitFor({timeout:40000});assert.equal(await active(label).getAttribute('aria-current'),'true');
       await section.locator('ul a').first().press('Enter');
       const target=rows[0][11].slice(1).split('?')[0];await ready(p,target);
       assert.equal(p.url(),address+rows[0][11]);await p.goBack();await reach();
       await section.locator('a[aria-current="true"]').filter({hasText:label}).waitFor({timeout:40000});assert.equal(await active(label).getAttribute('aria-current'),'true');
       await p.goForward();await ready(p,target);await p.goBack();await reach();
      }
     }
    }
    await active('All dated evidence').press('Enter');await p.waitForURL(url);await reach();
    await section.locator('a[aria-current="true"]').filter({hasText:'All dated evidence'}).waitFor({timeout:40000});
   }

   if(width===390&&!corrupt){
    const sample={source:'home-health',state:'MI',ccn:'239074'};
    const returnRoute=req('compare',{providers:'home-health:MI:239074:3b244338ff11e39258aa0620a4b3a6f1813c6b8569f0290380f06493e0344d3d|hospice:CA:051689:3e1cf8b371d40e78ad387a76da5487115c455279087b7672a21bfdc3847b1bb4'});
    const scoped=req('home-care-brief',{...sample,return:returnRoute,chronology:'notices'});
    await p.goto(address+scoped,{waitUntil:'domcontentloaded'});await reach();
    await section.locator('a[aria-current="true"]').filter({hasText:'Public notices only'}).waitFor({timeout:40000});
    assert.equal(await p.getByRole('link',{name:'Back to combined evidence report',exact:true}).getAttribute('href'),returnRoute);
    await active('Survey groups only').press('Enter');await p.waitForURL(address+req('home-care-brief',{...sample,return:returnRoute,chronology:'surveys'}));await reach();
    assert.equal(await p.getByRole('link',{name:'Back to combined evidence report',exact:true}).getAttribute('href'),returnRoute);
   }
   if(corrupt){assert.ok(fault.length>0);assert.match(await p.locator('#home-care-historical-legal-notice').innerText(),/unavailable/i)}
   if(width===390&&!corrupt){
    const sample={source:'home-health',state:'MI',ccn:'239074'};
    for(const bad of ['&chronology=unknown','&chronology=surveys&chronology=notices','&chronology=surveys&other=1']){
     await p.goto(address+req('home-care-brief',sample)+bad,{waitUntil:'domcontentloaded'});
     await p.getByText(/Ambiguous exact home care provider key|Invalid dated evidence type/).first().waitFor({timeout:15000});
     assert.equal(await section.count(),0);
    }
   }
   assert.deepEqual(errors,[]);console.log('PASS '+width+(corrupt?' corrupt notice shard':''));
  }finally{await ctx.close()}
 }
 try{await run(390,false);for(const n of [360,390,768,1024,1440,1920,2560,3440])await run(n,true);await run(390,true,true);}
 finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
