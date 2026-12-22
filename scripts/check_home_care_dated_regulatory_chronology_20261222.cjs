const BASE="20984c9733092d5a73f959ffb9aa1ebfa5b2e0f7", pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"66b2752b03dc65164f9c6d0679029c5e5ea4bf50","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"b87e1187e11aaaaf09f7980f9490dbabc31c317a"}, HELPER="function homeCareChronologyRows(rows){\n return rows.filter(x=>fiscalDate(x[8])&&(\n  (x[3]===homeCareBriefKinds[0]&&x[4]===\"exact_historical_group\")||\n  (x[3]===homeCareBriefKinds[1]&&x[4]===\"exact_historical_row\")\n )).sort((a,b)=>b[8].localeCompare(a[8])||a[3].localeCompare(b[3])||a[9].localeCompare(b[9])||a[11].localeCompare(b[11]));\n}\nfunction homeCareChronologyPanel(record,rows){\n const dated=homeCareChronologyRows(rows),days=new Map();\n for(const r of dated){if(!days.has(r[8]))days.set(r[8],[]);days.get(r[8]).push(r)}\n const surveys=dated.filter(x=>x[3]===homeCareBriefKinds[0]).length,notices=dated.length-surveys;\n const sec=panel(\"Reported dates at a glance\",node(\"p\",\"small\",\"Survey groups and public notices are separate historical records. A shared date or list order does not link them. The separate registry is a snapshot and is not treated as an event.\"));\n sec.id=\"home-care-dated-chronology\";\n sec.append(node(\"p\",\"small\",n(surveys)+\" dated survey groups · \"+n(notices)+\" dated public notices. These counts cover the verified retained evidence shown here, not all activity.\"));\n if(!dated.length){sec.append(node(\"p\",\"notice\",\"No verified dated survey group or notice can be shown. Check the individual source results below.\"));return sec}\n const details=add(node(\"details\"),node(\"summary\",null,\"Show \"+n(days.size)+\" reported \"+(days.size===1?\"date\":\"dates\")+\" (newest first)\"));\n for(const [date,items] of days){\n  const subset=node(\"ul\",\"distribution\");\n  for(const r of items){\n   const isSurvey=r[3]===homeCareBriefKinds[0],label=isSurvey?\"Open survey \"+r[9]:\"Open public notice \"+r[9];\n   subset.append(add(node(\"li\"),node(\"p\",null,r[3]+\" · \"+r[10]),\n    add(controls(),link(label,r[11],\"button secondary\"))));\n  }\n  const h=node(\"h3\",null,date);h.dataset.reportedDate=date;details.append(h,subset);\n }\n sec.append(details,add(controls(),button(\"Download dated chronology (CSV)\",()=>{\n  const base=location.origin+location.pathname;\n  csv(\"facilitysignal-home-care-chronology-\"+record.state+\"-\"+record.ccn+\".csv\",[\n   [...homeCareBriefFields.slice(0,-1),\"exact_evidence_url\"],\n   ...dated.map(r=>[...r.slice(0,-1),new URL(r[11],base).href])\n  ]);\n },\"secondary\")));\n return sec\n}\n";
function transform(src){
 const a="async function homeCareBrief(p,signal,epoch){",b='result.dataset.ready="true";loading.replaceWith(result)';
 if(src.split(a).length!==2)throw Error("unexpected brief entry");
 const i=src.indexOf(a),end=src.indexOf("\nasync function compare(",i);if(end<0)throw Error("unexpected brief extent");
 const segment=src.slice(i,end);if(segment.split(b).length!==2)throw Error("unexpected brief render");
 return src.slice(0,i)+HELPER+segment.replace(b,'result.dataset.ready="true";loading.replaceWith(homeCareChronologyPanel(record,rows),result)')+src.slice(end)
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
const fn=new Function('fiscalDate','homeCareBriefKinds',HELPER+'\nreturn homeCareChronologyRows')(s=>/^\d{4}-\d\d-\d\d$/.test(s)&&!Number.isNaN(Date.parse(s))&&new Date(s).toISOString().startsWith(s),['Reported survey group','Historical legal notice','Historical registry observation']);
const f=(kind,st,d,ref,href)=>['hospice','CA','123456',kind,st,'','','',d,ref,'',href];
const faux=[f('Reported survey group','exact_historical_group','2024-01-03','same','#1'),f('Historical legal notice','exact_historical_row','2024-01-03','same','#2'),f('Reported survey group','source_unavailable','2024-01-04','bad','#3'),f('Historical registry observation','exact_historical_registry_observation','2024-01-05','bad','#4'),f('Historical legal notice','exact_historical_row','2024-02-30','bad','#5'),f('Historical legal notice','exact_historical_row','','bad','#6')];
assert.deepEqual(fn(faux).map(x=>x[11]),['#2','#1']);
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
 async function session(width,edit,corrupt=false){
  const ctx=await browser.newContext({viewport:{width,height:900},acceptDownloads:true}),p=await ctx.newPage(),errors=[],fault=[];
  p.on('pageerror',e=>errors.push(e.message));
  await ctx.route(LOCAL+'**',async r=>{
   let name=new URL(r.request().url()).pathname.slice('/FacilitySignal/'.length);if(name==='product/')name=html;
   const a=edit&&name===js?changed:edit&&name===html?newHTML:baseline[name];
   const pass=/^web\/(?:baseline|cms-|directory|facilitysignal|delivery|nppes|public-directory|market-summary\.json|market-boundaries\.json)/.test(name);
   let d=a?{status:200,body:a}:pass?await get(HOST+name):{status:404,body:''};
   if(corrupt&&name==='web/cms-public-certification-notices/shards/notices.json'){fault.push(name);d={status:200,body:'{}'};}
   if(!pass&&!a)console.log('UNHANDLED '+name);
   return r.fulfill({status:d.status,body:d.body,contentType:name.endsWith('.js')?'text/javascript':name.endsWith('.css')?'text/css':name.endsWith('.json')?'application/json':'text/html'});
  });
  const address=LOCAL+'product/?utm_source=local-review';
  try{
   for(let i=0;i<(edit&&!corrupt?fixture.length:1);i++){
    const [source,state,ccn]=fixture[i],hash=req('home-care-brief',{source,state,ccn}),url=address+hash;
    await p.goto(url,{waitUntil:'domcontentloaded'});await ready(p,'home-care-brief');
    const sec=p.locator('#home-care-dated-chronology');
    if(!edit){assert.equal(await sec.count(),0);return}
    const rows=results[i].filter(r=>!corrupt||r[3]==='Reported survey group');
    assert.ok((await sec.innerText()).includes(rows.filter(r=>r[3]==='Reported survey group').length+' dated survey groups · '+rows.filter(r=>r[3]==='Historical legal notice').length+' dated public notices'));
    await sec.locator('summary').press('Enter');
    assert.deepEqual(await sec.locator('h3').allTextContents(),[...new Set(rows.map(r=>r[8]))]);
    assert.deepEqual(await sec.locator('ul a').evaluateAll(a=>a.map(x=>x.getAttribute('href'))),rows.map(r=>r[11]));
    assert.equal(await sec.locator('ul a').evaluateAll(a=>a.every(x=>{const p=x.getBoundingClientRect();return p.left>=0&&p.right<=innerWidth+1&&p.width>0})),true);
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);
    if(corrupt){assert.equal(fault.length,1);assert.match(await p.locator('#home-care-historical-legal-notice').innerText(),/unavailable/i);continue;}
    if(width===390||width===1440){
     const [dl]=await Promise.all([p.waitForEvent('download'),sec.getByRole('button',{name:'Download dated chronology (CSV)'}).click()]);
     const buffers=[];for await(const chunk of await dl.createReadStream())buffers.push(chunk);
     const lines=Buffer.concat(buffers).toString().trim().split('\r\n');assert.equal(lines.length,rows.length+1);
     assert.ok(lines[0].endsWith('"exact_evidence_url"'));
     assert.deepEqual(lines.slice(1),rows.map(r=>[...r.slice(0,-1),LOCAL+'product/'+r[11]].map(quote).join(',')));
     assert.ok(lines.every(l=>!l.includes('utm_source')));
     for(const row of [rows.find(r=>r[3]==='Reported survey group'),rows.find(r=>r[3]==='Historical legal notice')].filter(Boolean)){
      if(!await sec.locator('details').evaluate(e=>e.open))await sec.locator('summary').click();
      await sec.locator('ul a').filter({hasText:row[3]==='Reported survey group'?'Open survey '+row[9]:'Open public notice '+row[9]}).first().press('Enter');
      const target=row[11].slice(1).split('?')[0];await ready(p,target);
      assert.equal(p.url(),address+row[11]);
      await p.reload();await ready(p,target);
      await p.goBack();await ready(p,'home-care-brief');assert.equal(p.url(),url);
      await p.goForward();await ready(p,target);await p.goBack();await ready(p,'home-care-brief');
     }
    }
   }
   assert.deepEqual(errors,[]);console.log('PASS '+width+(corrupt?' corrupt notice shard':''));
  }finally{await ctx.close();}
 }
 try{await session(390,false);for(const w of [360,390,768,1024,1440,1920,2560,3440])await session(w,true);await session(390,true,true);}
 finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
