const BASE="7439ecadf37d6d14a14a1aa5cb08b7d1a8ee8e76",pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"81aa537d43fd8425723b500f40bf5081f12f7db5","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"da4c84c02ccd37c349b1f065482559d09359d131"},HELPER="function surveyYearBreakdown(groups,filters){\n const by=new Map();\n for(const g of groups){\n  const year=g.day.slice(0,4);\n  if(!by.has(year))by.set(year,{year,ids:new Set(),groups:0,rows:0,memos:0,first:g.day,last:g.day});\n  const a=by.get(year);a.ids.add(g.ccn);a.groups++;a.rows+=g.rows.length;a.memos+=g.memos;\n  if(g.day<a.first)a.first=g.day;\n  if(g.day>a.last)a.last=g.day;\n }\n return [...by.values()].sort((a,b)=>b.year.localeCompare(a.year)).map(a=>{\n  const lo=a.year+\"-01-01\",hi=a.year+\"-12-31\";\n  const f={...filters,page:\"\",from:filters.from&&filters.from>lo?filters.from:lo,\n   to:filters.to&&filters.to<hi?filters.to:hi,summary_edition:extensionQcorSources[filters.sid][1]};\n  return {...a,identifiers:a.ids.size,nonMemos:a.rows-a.memos,from:f.from,to:f.to,href:route(\"additional-regulatory\",f)}\n });\n}\nfunction surveyYearSummary(groups,filters){\n const years=surveyYearBreakdown(groups,filters),source=extensionQcorSources[filters.sid];\n const box=add(node(\"details\",\"panel\"),node(\"summary\",null,\"Review survey years (\"+n(years.length)+\")\"),\n  node(\"p\",\"small\",\"Counts reflect the matching archive records only. One survey group means one reported identifier, event ID and date. Identifiers may repeat in different years. No count is a finding count, current compliance status, or destination property.\"));\n box.id=\"retained-survey-years\";\n const output=node(\"ul\",\"distribution\");\n for(const z of years){\n  const row=node(\"li\");row.dataset.surveyYear=z.year;\n  row.append(node(\"h3\",null,z.year),node(\"p\",\"small\",\"Earliest to latest retained date in scope: \"+z.first+\" to \"+z.last+\".\"),\n   facts([[\"Source identifiers\",n(z.identifiers)],[\"Survey groups\",n(z.groups)],[\"Source rows\",n(z.rows)],\n    [\"Memo rows\",n(z.memos)],[\"Non-memo tag rows\",n(z.nonMemos)]]),\n   link(\"Open \"+z.year+\" source groups\",z.href,\"button secondary\"));output.append(row)\n }\n const exportYears=button(\"Download survey year summary (CSV)\",()=>{\n  const base=location.origin+location.pathname;\n  csv(\"facilitysignal-\"+filters.sid+\"-survey-year-summary.csv\",[\n   [\"source_family\",\"source_sha256\",\"archive_capture_utc\",\"reported_survey_year\",\"filter_from\",\"filter_to\",\"earliest_retained_survey_date\",\"latest_retained_survey_date\",\n    \"distinct_source_identifiers\",\"survey_groups\",\"source_rows\",\"memo_rows\",\"nonmemo_tag_rows\",\"edition_pinned_survey_results_url\"],\n   ...years.map(z=>[filters.sid,source[1],source[4],z.year,z.from,z.to,z.first,z.last,z.identifiers,z.groups,z.rows,z.memos,z.nonMemos,new URL(z.href,base).href])\n  ]);\n },\"secondary\");\n return add(box,add(controls(),exportYears),output)\n}\n";
function transform(src){
 const anchors=[
  'page="",ccn="",survey_id="",survey_day="",survey_pin="",survey_row=""}=p;',
  'const fields=["sid","browse","contains","survey_match","from","to","kind","page"],group=',
  'const filters={sid,browse,contains,survey_match,from,to,kind,page};',
  'async function browseAdditional(q,signal,epoch){',
  'sec.append(pager);\n  }else sec.append(node("p","notice",exactId?'
 ];
 if(anchors.some(x=>src.split(x).length!==2))throw Error("Unexpected exact survey browser baseline");
 return src.replace(anchors[0],anchors[0].replace('page=""','page="",summary_edition=""'))
  .replace(anchors[1],anchors[1].replace('"kind","page"','"kind","page","summary_edition"'))
  .replace(anchors[2],'if(q.has("summary_edition"))need(summary_edition===extensionQcorSources[sid][1],"The retained survey summary edition no longer matches");\n '+anchors[2].replace('kind,page','kind,page,summary_edition'))
  .replace(anchors[3],HELPER+anchors[3])
  .replace(anchors[4],anchors[4].replace("sec.append(pager);","sec.append(pager,surveyYearSummary(groups,f));"))
}

const {chromium}=require(process.env.PLAYWRIGHT_MODULE),assert=require('node:assert/strict'),{createHash}=require('node:crypto'),vm=require('node:vm');
const live='https://jeremyhennessy.github.io/FacilitySignal/',raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+BASE+'/',local='http://localhost:8151/FacilitySignal/';
const js='product/product.js',html='product/index.html',root='web/cms-qcor-extension/';
const sha=b=>createHash('sha256').update(b).digest('hex'),git=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const mem=new Map();function get(u){if(!mem.has(u))mem.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(25000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return mem.get(u);}
const fxs=[['FS-027','191856'],['FS-024','019801'],['FS-026','013401'],['FS-028','05X0010073'],['FS-029','16L008'],['FS-030','234509']];
const fmt=v=>String(v.toLocaleString('en-US'));
const q=(f)=>'#additional-regulatory?'+new URLSearchParams(f);
const ready=(page,view)=>page.locator('#content[data-ready="'+view+'"]').waitFor({timeout:45000});
async function sealed(p,d){const a=await get(live+root+p);assert.equal(a.status,200);assert.equal(sha(a.body),d);return JSON.parse(a.body);}
function independentlyGroup(records,scope){
 const groups=new Map();for(const [id,v] of Object.entries(records)){
  if(scope.survey_match==="exact"&&id!==scope.contains)continue;
  for(const r of v.rows){
   if(scope.from&&r[2]<scope.from||scope.to&&r[2]>scope.to)continue;
   const join=JSON.stringify([id,r[1],r[2]]);if(!groups.has(join))groups.set(join,[]);groups.get(join).push(r);
  }
 }
 const by=new Map();
 for(const [k,rows] of groups){
  const [id,evt,d]=JSON.parse(k),year=d.slice(0,4),mem=rows.filter(r=>r[3]==='memo').length;
  if(scope.kind==='mixed'&&(mem===0||mem===rows.length))continue;
  if(!by.has(year))by.set(year,{year,ids:new Set(),dates:[],counts:[],groups:[]});
  const z=by.get(year);z.ids.add(id);z.dates.push(d);z.counts.push([rows.length,mem]);z.groups.push([id,evt,d]);
 }
 return [...by.values()].sort((a,b)=>b.year.localeCompare(a.year)).map(z=>{
  const dates=z.dates.slice().sort(),rows=z.counts.reduce((s,a)=>s+a[0],0),m=z.counts.reduce((s,a)=>s+a[1],0);
  return {...z,expected:[z.ids.size,z.dates.length,rows,m,rows-m],first:dates[0],last:dates.at(-1)};
 });
}
function line(fields){return fields.map(v=>'"'+String(v).replaceAll('"','""')+'"').join(',')}
(async()=>{
 const baseline={},hosted={};
 for(const [name,pin] of Object.entries(pins)){
  const [a,b]=await Promise.all([get(raw+name),get(live+name)]);assert.equal(a.status,200);assert.equal(b.status,200);
  assert.equal(git(a.body),pin);baseline[name]=a.body;hosted[name]=git(b.body);
 }
 const changed=Buffer.from(transform(baseline[js].toString())),stamp=sha(changed).slice(0,16),baseStamp=sha(baseline[js]).slice(0,16);
 const newHTML=Buffer.from(baseline[html].toString().replace('product.js?v='+baseStamp,'product.js?v='+stamp));
 assert(!newHTML.equals(baseline[html]));new vm.Script(changed.toString());
 console.log('PINS '+JSON.stringify({js:git(changed),html:git(newHTML),stamp,hosted}));
 const manifest=await sealed('manifest.json','4f056c74aee5d710400dda02cff06c3350f48fa571c883431c9249439d09afe5');
 const fixture=[];
 for(const [sid,id] of fxs){
  const b=sid+'-'+String([...id].reduce((s,v)=>s+v.charCodeAt(0),0)%32).padStart(2,'0');
  const doc=await sealed('shards/'+b+'.json',manifest.shards[b].sha256);
  const f={sid,browse:'surveys',contains:id,survey_match:'exact'}, records=doc.records;
  const all=independentlyGroup(records,f);assert.ok(all.length);
  const scope=all.length>1?{...f,from:all.at(-1).first,to:all[0].last}:f;
  fixture.push({scope,records,expected:independentlyGroup(records,scope)});
 }
 const national={sid:'FS-027',browse:'surveys',from:'2022-05-01',to:'2026-08-26',kind:'mixed'}, regs={};
 const buckets=Object.keys(manifest.shards).filter(q=>q.startsWith(national.sid+'-'));
 const packs=await Promise.all(buckets.map(b=>sealed('shards/'+b+'.json',manifest.shards[b].sha256)));
 for(const pack of packs)for(const [id,rec] of Object.entries(pack.records)){assert(!Object.hasOwn(regs,id));regs[id]=rec;}
 const expected=independentlyGroup(regs,national);assert.ok(expected.length>1);
 console.log('SOURCE '+JSON.stringify({national:expected.map(z=>[z.year,z.expected,z.first,z.last]),exact:fixture.map(z=>[z.scope.sid,z.scope.contains,z.expected.map(k=>[k.year,k.expected])])}));
 const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE,headless:true});
 const address=local+'product/?utm_source=local-review';
 async function run(w,item,{edit=true,extra=false,wrong=false}={}){
  const c=await browser.newContext({viewport:{width:w,height:900},acceptDownloads:true}),p=await c.newPage(),errors=[],data=[];
  p.on('pageerror',e=>errors.push(e.message));
  await c.route(local+'**',async r=>{
   let path=new URL(r.request().url()).pathname.slice('/FacilitySignal/'.length);if(path==='product/')path=html;
   const a=edit&&path===js?changed:edit&&path===html?newHTML:baseline[path];
   const permitted=/^web\/(?:public-directory\/|market-summary\.json$|market-boundaries\.json$|cms-qcor-extension\/)/.test(path);
   const src=a?{status:200,body:a}:permitted?await get(live+path):{status:404,body:''};
   if(!a&&!permitted)console.log('UNHANDLED '+path);
   if(path.includes('cms-qcor-extension/shards/'))data.push(path);
   return r.fulfill({status:src.status,body:src.body,contentType:path.endsWith('.js')?'text/javascript':path.endsWith('.css')?'text/css':path.endsWith('.json')?'application/json':'text/html'});
  });
  const scope=wrong?{...item.scope,summary_edition:'stale'}:item.scope,sid=scope.sid,url=address+q(scope);
  try{
   await p.goto(url,{waitUntil:'domcontentloaded'});await ready(p,'additional-regulatory');
   const details=p.locator('#retained-survey-years');
   if(wrong){assert.match(await p.locator('#content').innerText(),/No other record was selected/);assert.equal(data.length,0);return;}
   if(!edit){assert.equal(await details.count(),0);return;}
   await details.locator('summary').press('Enter');
   const rows=details.locator('[data-survey-year]');assert.equal(await rows.count(),item.expected.length);
   const dateLinks=[];
   for(let i=0;i<item.expected.length;i++){
    const z=item.expected[i],row=rows.nth(i),anchor=row.locator('a');
    assert.equal(await row.getAttribute('data-survey-year'),z.year);
    assert.deepEqual(await row.locator('dd').allTextContents(),z.expected.map(fmt));
    assert.match(await row.innerText(),new RegExp(z.first+' to '+z.last));
    const href=await anchor.getAttribute('href'),rt=new URLSearchParams(href.split('?')[1]);dateLinks.push(href);
    assert.equal(rt.get('summary_edition'),manifest.sources[sid].source_sha256);
    for(const x of ['contains','survey_match','kind'])assert.equal(rt.get(x),scope[x]??null);
    assert.equal(rt.get('page'),null);
    assert.equal(rt.get('from'),scope.from&&scope.from>z.year+'-01-01'?scope.from:z.year+'-01-01');
    assert.equal(rt.get('to'),scope.to&&scope.to<z.year+'-12-31'?scope.to:z.year+'-12-31');
    assert.ok(await anchor.evaluate(a=>{const r=a.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1&&r.width>0;}));
   }
   assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);
   if(extra){
    const [dl]=await Promise.all([p.waitForEvent('download'),details.getByRole('button',{name:'Download survey year summary (CSV)'}).click()]);
    const all=[];for await(const x of await dl.createReadStream())all.push(x);
    const lines=Buffer.concat(all).toString().trim().split('\r\n');
    assert.ok(lines[0].endsWith('"edition_pinned_survey_results_url"'));
    assert.deepEqual(lines.slice(1),item.expected.map((z,i)=>{
     const rt=new URLSearchParams(dateLinks[i].split('?')[1]);return line([sid,manifest.sources[sid].source_sha256,manifest.sources[sid].source_capture,z.year,rt.get('from'),rt.get('to'),z.first,z.last,...z.expected,local+'product/'+dateLinks[i]]);
    }));
    assert.ok(!lines.some(x=>x.includes('utm_source')));
    await rows.first().locator('a').press('Enter');await ready(p,'additional-regulatory');
    assert.equal(p.url(),address+dateLinks[0]);
    const list=p.locator('#survey-groups tbody tr');await list.first().locator('a[href*="summary_edition="]').waitFor({timeout:45000});assert.ok(await list.count()>0);
    assert.ok((await list.locator('td:nth-child(3)').allTextContents()).every(d=>d.startsWith(item.expected[0].year)));
    const href=await list.first().locator('a').getAttribute('href');
    await list.first().locator('a').click();await ready(p,'additional-regulatory');
    assert.equal(p.url(),address+href);
    await p.locator('#survey-row-list tbody tr').first().waitFor({timeout:45000});assert.ok(await p.locator('#survey-row-list tbody tr').count()>0);
    await p.reload();await ready(p,'additional-regulatory');
    await p.goBack();await ready(p,'additional-regulatory');assert.equal(p.url(),address+dateLinks[0]);
    await p.goBack();await ready(p,'additional-regulatory');assert.equal(p.url(),url);
    await p.goForward();await ready(p,'additional-regulatory');assert.equal(p.url(),address+dateLinks[0]);
   }
   assert.deepEqual(errors,[]);
   if(scope.survey_match==='exact')assert.equal(new Set(data).size,1);
   else assert.equal(new Set(data).size,buckets.length);
   console.log('PASS '+w+' '+sid+' '+(scope.contains||'national'));
  }finally{await c.close()}
 }
 try{
  await run(390,fixture[0],{edit:false});
  const ws=[360,390,768,1024,1440,1920,2560,3440];
  for(let i=0;i<ws.length;i++)await run(ws[i],fixture[i%fixture.length],{extra:i===1||i===4});
  const nat={scope:national,expected};
  await run(390,nat,{extra:true});await run(1440,nat,{extra:true});await run(390,fixture[0],{wrong:true});
  console.log('PASS stale edition refused before shard retrieval');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
