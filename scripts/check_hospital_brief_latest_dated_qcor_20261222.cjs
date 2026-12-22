const BASE="8dc0814a2a389719c9cdfb32ccc826f46f0339b1",pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"f17d94769564f5950cd02b0ff67b46b644e974de","product/index.html":"805775b9eb26a820dfb355a52c85c1373cfc97d8"};
function transform(src){
 const anchors=[
 "function hospitalBriefRows(r,qcor,emtala,general,reports,hpt,notices,balances){",
 'put("Historical regulatory evidence","Most recent retained hospital QCOR survey date",latest?.[2]??null,"source date",raw?(latest?"reported":"date_not_reported"):state,capture,source,sha,association,"survey_date",latestHref);',
 'if(candidates.length===1)links.push(link("Open "+sourceLabel(candidates[0])+" directory candidate",route("facility",{source:candidates[0],ccn,state,return:route("hospital-regulatory",back)}),"button secondary"));',
 'ordinal:x[0],source:p.source,...timelineReturn})),x[4],x[5],x[6],x[7]==="memo"?"Memo":"Deficiency-tag observation"])),pager);',
 '["NYC reported building benchmarks","NYC reported boiler inspections"].includes(x.section)?location.origin',
 'if(["NYC reported building benchmarks","NYC reported boiler inspections"].includes(section))app.append(node("p","small",propertyRows.find(row=>row.section===section).association));'
 ];
 if(anchors.some(x=>src.split(x).length!==2))throw Error("Unexpected candidate baseline");
 return src.replace(anchors[0],`function hospitalBriefLatestQcor(r,raw,latest,base){
 const section="Latest dated hospital QCOR observations";
 const association="Exact reported hospital CCN and state. This is the latest usable survey date in the retained QCOR edition, not the current inspection status. Event IDs and dates form source keys; tag and memo rows are not distinct inspections. EMTALA is not combined.";
 const atDate=raw.filter(x=>x[2]===latest),groupable=atDate.filter(x=>typeof x[1]==="string"&&x[1].trim()!=="");
 const {groups}=hospitalReportedSurveyGroups(groupable),ordinalCounts=new Map();
 for(const x of raw)ordinalCounts.set(x[0],(ordinalCounts.get(x[0])||0)+1);
 const linked=groups.filter(g=>g.ordinal>0&&ordinalCounts.get(g.ordinal)===1);
 const href=route("hospital-regulatory",{ccn:r.ccn,state:r.state,qcor_view:"survey"});
 const row=(metric,value,unit,reference=null,path=href)=>({...base,section,association,period:latest,metric,value,unit,reference,href:path,state:value===0?"reported_zero":"reported"});
 const result=[row("Retained source rows on this date",atDate.length,"source rows"),
  row("Dated rows without a usable event ID",atDate.length-groupable.length,"source rows"),
  row("Survey keys without a unique exact source anchor",groups.length-linked.length,"reported survey keys")];
 for(const g of linked){
  const path=route("hospital-finding",{ccn:r.ccn,state:r.state,ordinal:g.ordinal,qcor_view:"survey",brief:"1",brief_event:g.event,brief_date:latest,brief_edition:base.sha});
  const ref=g.event+" · row "+g.ordinal;
  result.push(row(g.event+" · deficiency-tag observations",g.tags,"source rows",ref,path),row(g.event+" · memo observations",g.memos,"source rows",ref,path));
 }
 return result
}
`+anchors[0])
 .replace(anchors[1],anchors[1]+'\n   if(latest)rows.push(...hospitalBriefLatestQcor(r,raw,latest[2],{source,sha}));')
 .replace(anchors[2],`const briefReturn=p.brief==="1";
 if(briefReturn)need(p.brief_edition===hospitalQcorSource&&p.brief_event===row[1]&&p.brief_date===row[2]&&fiscalDate(p.brief_date)&&typeof row[1]==="string"&&row[1].trim()!==""&&candidates.length===1&&candidates[0]==="hospital","The exact hospital brief survey key or edition could not be verified; no other record was substituted.");
 if(briefReturn)links.unshift(link("Back to hospital evidence brief",route("hospital-brief",{source:"hospital",ccn,state}),"button secondary"));
 `+anchors[2])
 .replace(anchors[3],anchors[3].replace("source:p.source,...timelineReturn",'source:p.source,...(briefReturn?{brief:"1",brief_event:p.brief_event,brief_date:p.brief_date,brief_edition:p.brief_edition}:{}),...timelineReturn'))
 .replace(anchors[4],anchors[4].replace('"NYC reported boiler inspections"','"NYC reported boiler inspections","Latest dated hospital QCOR observations"'))
 .replace(anchors[5],anchors[5]+'\n  if(section==="Latest dated hospital QCOR observations")app.append(node("p","small",rows.find(row=>row.section===section).association));');
}

const {chromium}=require(process.env.PLAYWRIGHT_MODULE);
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const live='https://jeremyhennessy.github.io/FacilitySignal/',raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+BASE+'/',origin='http://localhost:8131/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'),git=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const mem=new Map();function get(u){if(!mem.has(u))mem.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(25000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return mem.get(u);}


const make=new Function("route","fiscalDate","function hospitalBriefLatestQcor(r,raw,latest,base){\n const section=\"Latest dated hospital QCOR observations\";\n const association=\"Exact reported hospital CCN and state. This is the latest usable survey date in the retained QCOR edition, not the current inspection status. Event IDs and dates form source keys; tag and memo rows are not distinct inspections. EMTALA is not combined.\";\n const atDate=raw.filter(x=>x[2]===latest),groupable=atDate.filter(x=>typeof x[1]===\"string\"&&x[1].trim()!==\"\");\n const {groups}=hospitalReportedSurveyGroups(groupable),ordinalCounts=new Map();\n for(const x of raw)ordinalCounts.set(x[0],(ordinalCounts.get(x[0])||0)+1);\n const linked=groups.filter(g=>g.ordinal>0&&ordinalCounts.get(g.ordinal)===1);\n const href=route(\"hospital-regulatory\",{ccn:r.ccn,state:r.state,qcor_view:\"survey\"});\n const row=(metric,value,unit,reference=null,path=href)=>({...base,section,association,period:latest,metric,value,unit,reference,href:path,state:value===0?\"reported_zero\":\"reported\"});\n const result=[row(\"Retained source rows on this date\",atDate.length,\"source rows\"),\n  row(\"Dated rows without a usable event ID\",atDate.length-groupable.length,\"source rows\"),\n  row(\"Survey keys without a unique exact source anchor\",groups.length-linked.length,\"reported survey keys\")];\n for(const g of linked){\n  const path=route(\"hospital-finding\",{ccn:r.ccn,state:r.state,ordinal:g.ordinal,qcor_view:\"survey\",brief:\"1\",brief_event:g.event,brief_date:latest,brief_edition:base.sha});\n  const ref=g.event+\" · row \"+g.ordinal;\n  result.push(row(g.event+\" · deficiency-tag observations\",g.tags,\"source rows\",ref,path),row(g.event+\" · memo observations\",g.memos,\"source rows\",ref,path));\n }\n return result\n}\nfunction hospitalReportedSurveyGroups(rows){\n const groups=new Map();let ungrouped=0;\n for(const r of rows){\n  if(typeof r[1]!==\"string\"||r[1]===\"\"||!fiscalDate(r[2])){ungrouped++;continue}\n  const key=JSON.stringify([r[1],r[2]]);\n  const g=groups.get(key)||{event:r[1],date:r[2],ordinal:r[0],tags:0,memos:0};\n  g.ordinal=Math.min(g.ordinal,r[0]);\n  if(r[7]===\"tag\")g.tags++;else g.memos++;\n  groups.set(key,g)\n }\n return {groups:[...groups.values()].sort((a,b)=>b.date.localeCompare(a.date)||a.event.localeCompare(b.event)||a.ordinal-b.ordinal),ungrouped}\n}\n;return hospitalBriefLatestQcor");
const run=make((name,input)=>"#"+name+"?"+new URLSearchParams(input),function fiscalDate(v){return /^\d{4}-\d{2}-\d{2}$/.test(v||"")});
const fixture=(ord,event,date,kind)=>[ord,event,date,"","","","",kind,null,null];
const test=run({ccn:"031311",state:"AZ"},[
fixture(1,"OLD","2024-12-04","tag"),fixture(2,"","2024-12-05","tag"),
fixture(3,"   ","2024-12-05","tag"),fixture(4,"A","2024-12-05","memo"),
fixture(5,"A","2024-12-05","tag"),fixture(7,"B","2024-12-05","tag"),
fixture(7,"DUPLICATE ON OTHER DATE","2024-10-05","tag"),
fixture(8,"NO DATE",null,"tag")
],"2024-12-05",{});
assert.deepEqual(test.map(x=>x.value),[5,2,1,1,1]);
assert(test[3].href.includes("ordinal=4&"));
assert(test.every(x=>!x.href.includes("ordinal=7&")));

const prop='#hospital-brief?source=hospital&state=AZ&ccn=031311';
const js='product/product.js',html='product/index.html';
const direct = hash=>origin+'product/?utm_source=isolated_candidate'+hash;
const ready=(p,s)=>p.locator('#content[data-ready="'+s+'"]').waitFor({timeout:45000});
const slug="hospital-brief-latest-dated-hospital-qcor-observations";
const section="Latest dated hospital QCOR observations";
(async()=>{
 const baseline={}, hosted={};
 for(const [path,pin] of Object.entries(pins)){
  const [a,b]=await Promise.all([get(raw+path),get(live+path)]);
  assert.equal(a.status,200);assert.equal(b.status,200);
  assert.equal(git(a.body),pin);baseline[path]=a.body;hosted[path]=git(b.body);
 }
 const baseStamp=sha(baseline[js]).slice(0,16),changed=Buffer.from(transform(baseline[js].toString())),stamp=sha(changed).slice(0,16);
 const newHTML=Buffer.from(baseline[html].toString().replace('product.js?v='+baseStamp,'product.js?v='+stamp));
 assert(!newHTML.equals(baseline[html]));new(require('node:vm').Script)(changed.toString());
 console.log('PINS '+JSON.stringify({js:git(changed),html:git(newHTML),stamp,baseStamp,hosted}));
 let shard=await get(live+'web/cms-qcor-hospital/shards/AZ-1.json'),man=await get(live+'web/cms-qcor-hospital/manifest.json');
 assert.equal(shard.status,200);assert.equal(man.status,200);
 assert.equal(sha(shard.body),JSON.parse(man.body.toString()).shards['AZ-1'].sha256);
 const record=JSON.parse(shard.body.toString()).records['031311'];assert.deepEqual(record.directory_sources,['hospital']);
 const date=record.rows.map(r=>r[2]||'').filter(x=>/^\d{4}-\d{2}-\d{2}$/.test(x)).sort().at(-1);
 const latest=record.rows.filter(r=>r[2]===date);
 assert.equal(date,'2024-12-05');assert.equal(latest.length,14);assert.equal(record.rows.length-latest.length,90);
 assert.deepEqual([...new Set(latest.map(x=>x[1]))].sort(),['0X5C11','0X5C21']);
 const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE,headless:true});
 async function session(width,edited){
  const c=await browser.newContext({viewport:{width,height:900},acceptDownloads:true}),p=await c.newPage(),errors=[];
  p.on('pageerror',e=>errors.push(e.message));
  await c.route(origin+'**',async r=>{
   let n=new URL(r.request().url()).pathname.slice('/FacilitySignal/'.length);if(n==='product/')n=html;
   const local=edited&&n===js?changed:edited&&n===html?newHTML:baseline[n];
   const a=local?{status:200,body:local}:n.startsWith('web/')?await get(live+n):{status:404,body:''};
   return r.fulfill({status:a.status,body:a.body,contentType:n.endsWith('.js')?'text/javascript':n.endsWith('.css')?'text/css':n.endsWith('.json')?'application/json':'text/html'});
  });
  try{
   await p.goto(direct(prop),{waitUntil:'domcontentloaded'});await ready(p,'hospital-brief');
   const table=p.locator('#'+slug+' table').or(p.locator('table#'+slug)).or(p.getByRole('table',{name:section,exact:true}));
   if(!edited){assert.equal(await table.count(),0);return;}
   const rows=table.locator('tbody tr');
   assert.equal(await rows.count(),7);
   const check = [
    ['Retained source rows on this date','14'],['Dated rows without a usable event ID','0'],
    ['Survey keys without a unique exact source anchor','0'],['0X5C11 · deficiency-tag observations','1'],
    ['0X5C11 · memo observations','1'],['0X5C21 · deficiency-tag observations','10'],['0X5C21 · memo observations','2']
   ];
   for(let i=0;i<7;i++){const v=await rows.nth(i).locator('td').allTextContents();assert.deepEqual(v.slice(0,2),check[i]);assert.equal(v[3],date);}
   assert.deepEqual(errors,[]);assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);
   if(width===390||width===1440){
    const download=await Promise.all([p.waitForEvent('download'),p.getByRole('button',{name:'Download hospital evidence brief CSV'}).click()]).then(a=>a[0]);
    const stream=await download.createReadStream(),data=[];for await(const b of stream)data.push(b);
    const lines=Buffer.concat(data).toString().split('\r\n').filter(l=>l.includes('"'+section+'"'));
    assert.equal(lines.length,7);assert.equal(lines.filter(l=>l.includes('ordinal=9221')).length,2);assert.equal(lines.filter(l=>l.includes('ordinal=9223')).length,2);assert(lines.every(l=>!l.includes('utm_source')));
    await rows.nth(5).getByRole('link').click();await ready(p,'hospital-finding');
    assert.match(await p.locator('#hospital-finding-record').innerText(),/0X5C21/);
    assert.match(await p.locator('#hospital-finding-event').innerText(),/Deficiency-tag observations\s+10/);
    await p.reload();await ready(p,'hospital-finding');
    await p.getByRole('link',{name:'Back to hospital evidence brief'}).click();await ready(p,'hospital-brief');
    await p.goBack();await ready(p,'hospital-finding');await p.goForward();await ready(p,'hospital-brief');
    const exactHref=await rows.nth(5).getByRole('link').getAttribute('href');
    assert(exactHref.includes('brief_event=0X5C21')&&exactHref.includes('brief_date=2024-12-05')&&exactHref.includes('brief_edition=0827c'));
    await p.goto(direct(exactHref.replace('brief_event=0X5C21','brief_event=0X5C11')),{waitUntil:'domcontentloaded'});
    await ready(p,'error');assert.match(await p.locator('#content').innerText(),/no other record was substituted/);
    await p.goto(direct(exactHref.replace('brief_edition=0827c','brief_edition=stale')),{waitUntil:'domcontentloaded'});
    await ready(p,'error');
    assert.deepEqual(errors,[]);
   }
   console.log('PASS '+width);
  }finally{await c.close();}
 }
 try{await session(390,false);for(const w of [360,390,768,1024,1440,1920,2560,3440])await session(w,true);}
 finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
