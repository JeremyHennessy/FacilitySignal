
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="1e545b2d47e0b93bd947329a82f66d7989be7a91", pins={"product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d","product/index.html":"1fa8534d6dbcafefa7dbd48ff8ef66814583a0af","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"e0cc99f96823eaab49457b3b49d037124e6af13b"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const em='web/cms-qcor-emtala/', manifestSha='3f031da1b74a89b68b8c234f8833fe80f9010e4ed21cc60d96f2288778757713';
const cached=new Map(), file=(u)=>{if(!cached.has(u))cached.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cached.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}

const cases=[{"source":"hospital","edition":"48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5.b4aa66f4d1d3022a2edef36ef2c971ca6b5f042f04166fd405e9b59f3faf11d4.6a4aacb73dfd4fb9e1e4c7036869fc4e56b7981206c2ab7bafc38a98993a1b36","rows":["AZ:030030:817892","AZ:030094:817798"],"report":"817892","sourceSelector":"#hospital-finding-record","finding":"hospital-finding","latest":"7343","latestLabel":"Memo row 7343","counts":[["1","0","1","0"],["0","0","0","0"]],"start":"2024-04-01","end":"2025-03-31"},{"source":"nursing","edition":"fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f.f3d7547a84713553d25f863c07eb4e00ac8561d8e84a69b83c1762794ca4ffc7","rows":["AZ:035070:1421179","AZ:035083:1421187"],"report":"1421179","finding":"nursing-finding","latest":"6","latestLabel":"Health F0600","counts":[["8","4"],null],"start":"2024-01-01","end":"2024-12-31"}];


async function detailFixture(f){
 const hospital=f.source==='hospital',root='web/cms-'+(hospital?'qcor-hospital':'nursing-regulatory')+'/';
 const mf=await file(live+root+'manifest.json'),m=JSON.parse(mf.body);assert.equal(mf.status,200);
 const man=sha(mf.body), per=[];
 for(const key of f.rows){
  const [state,ccn,report]=key.split(':');
  const bucket=state+'-'+([...ccn].reduce((sum,x)=>sum+x.charCodeAt(0),0)%8),rel=root+'shards/'+bucket+'.json';
  const x=await file(live+rel);assert.equal(x.status,200);assert.equal(sha(x.body),m.shards[bucket].sha256);
  const r=JSON.parse(x.body).records[ccn];
  const window=x=>typeof x==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(x)&&x>=f.start&&x<=f.end;
  if(hospital){assert.deepEqual(r.directory_sources,['hospital']);per.push(r.rows.filter(row=>window(row[2])).sort((a,b)=>b[2].localeCompare(a[2])||a[0]-b[0]).map(row=>({family:'hospital_qcor',type:row[7],row,ordinal:row[0],ccn,report,state,sha:m.source.source_sha256,dataset:'QCOR Hospital 2567'})))}
  else {const rows=['health_citations','fire_citations'].flatMap(family=>r[family].map((row,i)=>({family,row,position:i+1,ccn,state,report,sha:m.sources[family].source_sha256,dataset:m.sources[family].dataset})).filter(x=>window(x.row[0])));rows.sort((a,b)=>b.row[0].localeCompare(a.row[0])||a.family.localeCompare(b.family)||a.position-b.position);per.push(rows)}
 }
 return {fields:hospital?m.source.fields:m.sources.health_citations.fields,man,per,root};
}
function csvLiteral(v){if(v==null)return '';const s=String(v);return (typeof v==='number'&&v<0)?s:/^[\s]*[=+@-]/.test(s)?"'"+s:s}
async function exportDetails(page,table,f,fx,coverage,expected){
 const download=page.waitForEvent('download',{timeout:10000});await table.getByRole('button',{name:'Export retained in-period evidence rows CSV',exact:true}).click();
 const data=parse(require('node:fs').readFileSync(await (await download).path(),'utf8')), hdr=data.shift(), key=k=>{const i=hdr.indexOf(k);assert(i>=0,k);return i};
 assert.equal(data.length,expected.length);assert.deepEqual(hdr.slice(-fx.fields.length),fx.fields);
 for(let j=0;j<data.length;j++){
  const row=data[j],e=expected[j];
  for(const [k,v] of Object.entries({form:f.source,state:e.state,ccn:e.ccn,report_key:e.report,period_begin:f.start,period_end:f.end,source_family:e.family,source_dataset:e.dataset,source_sha256:e.sha,regulatory_manifest_sha256:fx.man,retained_position:e.position?String(e.position):'',compare_source_coverage:coverage}))assert.equal(row[key(k)],v,k);
  assert.deepEqual(row.slice(-fx.fields.length),e.row.map(csvLiteral));
  const src=new URL(row[key('original_evidence_url')]), report=new URL(row[key('exact_report_url')]);for(const x of [src,report]){assert.equal(x.search,'');assert.equal(x.pathname,'/FacilitySignal/product/');}
  const [view,q]=src.hash.split('?'),query=new URLSearchParams(q);assert.equal(view,'#'+f.finding);assert.equal(query.get('ccn'),e.ccn);assert.equal(query.get('state'),e.state);assert.equal(query.get('fiscal_report'),e.report);assert(query.get('fiscal_return').startsWith('#fiscal-evidence?'));
  if(e.ordinal)assert.equal(query.get('ordinal'),String(e.ordinal));else{assert.equal(query.get('position'),String(e.position));assert.equal(query.get('family'),e.family);}
  assert.equal(new URLSearchParams(report.hash.split('?')[1]).get('report'),e.report);
 }
 return data.length;
}

(async()=>{
const exactPublic=async (p,pin)=>{const r=await file(live+p);assert.equal(r.status,200,p);assert.equal(sha(r.body),pin,p);return JSON.parse(r.body);};
const affiliation=await exactPublic('web/nursing-chain-evidence.json','93c9c581f78511e79a22255524c14f2b34a62545598a8633eea6bb6efab22322');
const hc=await exactPublic('web/hcris-capacity/snf.json','fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f');
const aff=new Map(affiliation.members.map(([ccn,st,id])=>[st+':'+ccn,id]));
const groups=new Map(affiliation.groups.map(([id,name])=>[id,name]));
const nr=cases[1], noGroup=hc.records.find(x=>x.state==='AZ'&&x.period_begin===nr.start&&x.period_end===nr.end&&aff.get(x.state+':'+x.ccn)===null);
assert(noGroup,'no exact unassigned fixture in the same period');
for(const f of cases)f.fx=await detailFixture(f);
const v={}; for(const [p,h] of Object.entries(pins)){const r=await file(raw+p);assert.equal(r.status,200,p);assert.equal(git(r.body),h,p);v[p]=sha(r.body)}
assert.equal(v['product/product.js'],'f264cdf316a0a2bbd2e8cbbf5e7578dc0d393d43d3dd7157528e137917fb0f49');assert.equal(v['product/index.html'],'b721eb2e891ab8dd3f073d38611d3de3ef8c96dd0d5948c77cf16b992b5016cd');const html=(await file(raw+'product/index.html')).body.toString();for(const p of ['client.css','product.css','product.js'])assert(html.includes(p+'?v='+v['product/'+p].slice(0,16)));
const b=await chromium.launch({...(process.env.BROWSER_EXECUTABLE ? {executablePath:process.env.BROWSER_EXECUTABLE} : {}),chromiumSandbox:true});
try{const evidence=[];
for(const width of [390,1440]){
const ctx=await b.newContext({viewport:{width,height:900},acceptDownloads:true});
try{
 const page=await ctx.newPage(),errors=[],failed=[];const mock=new Set();page.on('pageerror',e=>errors.push(String(e)));
 await ctx.route('**/*',async route=>{const u=new URL(route.request().url());const p=u.pathname.replace(/^\/FacilitySignal\//,'').replace(/^product\/$/,'product/index.html');
 if(u.origin!=='http://localhost:8120'||!u.pathname.startsWith('/FacilitySignal/')||(!pins[p]&&!p.startsWith('web/'))){await route.abort();return}
 try{if(mock.has(p)){await route.fulfill({status:503,body:'fixture source unavailable',contentType:'text/plain'});return}const f=await file((pins[p]?raw:live)+p);if(f.status!==200)failed.push([p,f.status]);await route.fulfill({status:f.status,body:f.body,contentType:p.endsWith('.js')?'application/javascript':p.endsWith('.css')?'text/css':p.endsWith('.json')?'application/json':'text/html'})}
 catch(e){failed.push([p,String(e)]);await route.abort()}
 });
 const ready=s=>page.locator('main[data-ready="'+s+'"]').waitFor({state:'visible',timeout:22000});
 for(const f of cases){
 const hash='#fiscal-evidence?'+new URLSearchParams({source:f.source,edition:f.edition,reports:f.rows.join('|')});
 await page.goto(base+'product/?utm_source=fiscal_qa'+hash);try{await ready('fiscal-evidence')}catch(e){throw Error((await page.locator('main').innerText()).slice(0,950)+' failures '+JSON.stringify(failed)+' '+e)}
 const table=page.locator('#public-fiscal-regulatory[data-ready=true]');await table.waitFor({timeout:22000});
 const reportRows=page.locator('#public-fiscal-exact-reports tbody tr'), regulatory=table.locator('tbody tr');assert.equal(await reportRows.count(),2);assert.equal(await regulatory.count(),2);
 const org=page.locator('#public-fiscal-organizations');
 if(f.source==='hospital')assert.equal(await org.count(),0);
 else{
  await page.locator('#public-fiscal-organizations[data-ready=true]').waitFor({timeout:22000});
  const members=org.locator('tbody tr');assert.equal(await members.count(),2);
  assert.match(await org.innerText(),/does not establish affiliation during that fiscal period, ownership, or an expense connection/i);
  let pick=null,gr=null, assigned=0;
  for(let i=0;i<f.rows.length;i++){
   const [st,ccn,rk]=f.rows[i].split(':'),id=aff.get(st+':'+ccn),row=members.nth(i);
   const cells=await row.locator('td').allTextContents();assert.equal(cells[1],st+' '+ccn);assert.equal(cells[2],rk);
   const a=row.getByRole('link',{name:/Open same-date member chronology/});
   if(id===null){assert.equal(cells[3],'No group reported in this edition');assert.equal(await a.count(),0);}
   else{
    const name=groups.get(id);assert(name);assert.equal(cells[3],name+' · CMS group '+id);
    const href=await a.getAttribute('href');const [view,raw]=href.split('?');const p=new URLSearchParams(raw);
    assert.equal(view,'#organizations');assert.deepEqual(Object.fromEntries(p),{id,state:st,regulatory:'1',orgdates:'1',od_axis:'health_citations:survey_date',od_from:f.start,od_to:f.end});
    assert.equal(new URL(page.url()).search,'?utm_source=fiscal_qa');assert.equal([...p].length,7);
    if(!pick){pick=a;gr={id,name,st,ccn};}assigned++;
   }
  }
  assert(pick,'no assigned exact source record');
  await pick.focus();await pick.press('Enter');await ready('organizations');
  await page.locator('#organization-regulatory-report[data-ready=true]').waitFor({timeout:22000});
  const cp=page.locator('#organization-regulatory-dates');
  assert.equal(await cp.locator('input[name=od_from]').inputValue(),f.start);
  assert.equal(await cp.locator('input[name=od_to]').inputValue(),f.end);
  assert.equal(await cp.locator('select[name=od_axis]').inputValue(),'health_citations:survey_date');
  assert.equal(await page.getByRole('heading',{name:gr.name,exact:true}).count(),1);
  const urlRoot='web/cms-nursing-regulatory/', mf=await file(live+urlRoot+'manifest.json');
  assert.equal(mf.status,200);assert.equal(sha(mf.body),f.fx.man);
  const sourceMan=JSON.parse(mf.body), fields=sourceMan.sources.health_citations.fields, datePos=fields.indexOf('survey_date');
  assert(datePos>=0);
  const selected=affiliation.members.filter(([c,state,id])=>state===gr.st&&id===gr.id);
  const bucket=(state,ccn)=>state+'-'+([...ccn].reduce((sum,x)=>sum+x.charCodeAt(0),0)%8);
  const expected=new Map();
  for(const [ccn,st] of selected){
   const k=bucket(st,ccn), sh=await file(live+urlRoot+'shards/'+k+'.json');
   assert.equal(sh.status,200);assert.equal(sha(sh.body),sourceMan.shards[k].sha256);
   const records=JSON.parse(sh.body).records[ccn].health_citations;
   for(const [ix,rec] of records.entries()){
    const d=rec[datePos];
    if(typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&d>=f.start&&d<=f.end)expected.set(ccn+':'+(ix+1),rec);
   }
  }
  assert(expected.size>0);const n=new Intl.NumberFormat('en-US');
  assert((await cp.locator('p.notice').innerText()).startsWith(n.format(expected.size)+' matching date references'));
  const evt=page.waitForEvent('download',{timeout:12000});await cp.getByRole('button',{name:'Export matching source rows (CSV)',exact:true}).click();
  const csvData=parse(require('node:fs').readFileSync(await (await evt).path(),'utf8')), hh=csvData.shift();
  const col=k=>{const i=hh.indexOf(k);assert(i>=0,k);return i};
  assert.deepEqual(hh.slice(-fields.length),fields);
  const got=new Set();
  for(const row of csvData){
   const ccn=row[col('directory_ccn')], k=ccn+':'+row[col('retained_pack_position')];
   assert(expected.has(k)&&!got.has(k),k);got.add(k);
   assert.deepEqual(row.slice(-fields.length),expected.get(k).map(csvLiteral));
   assert.equal(row[col('directory_state')],gr.st);assert.equal(row[col('cms_chain_id')],gr.id);
   assert.equal(row[col('inclusive_from')],f.start);assert.equal(row[col('inclusive_through')],f.end);
   const e=new URL(row[col('provider_evidence_url')]);assert.equal(e.search,'');assert.equal(new URLSearchParams(e.hash.split('?')[1]).get('ccn'),ccn);
  }
  assert.equal(got.size,expected.size);
  console.log(JSON.stringify({independentChronologyRows:got.size,group:gr.id,members:selected.length,width,source:sourceMan.sources.health_citations.source_sha256,manifest:sha(mf.body)}));

  await page.goBack();await ready('fiscal-evidence');await table.waitFor();
  assert.equal(new URL(page.url()).hash,hash);
  await page.goForward();await ready('organizations');await cp.waitFor();
  await page.goBack();await ready('fiscal-evidence');await table.waitFor();
  if(width===390||width===1440){
   const alt='#fiscal-evidence?'+new URLSearchParams({source:f.source,edition:f.edition,reports:[f.rows[0],noGroup.state+':'+noGroup.ccn+':'+noGroup.report_key].join('|')});
   await page.goto(base+'product/'+alt);await ready('fiscal-evidence');
   await page.locator('#public-fiscal-organizations[data-ready=true]').waitFor({timeout:22000});
   const absent=org.locator('tbody tr').last();assert.equal((await absent.locator('td').allTextContents())[3],'No group reported in this edition');assert.equal(await absent.getByRole('link',{name:/Open same-date member chronology/}).count(),0);
   mock.add('web/nursing-chain-evidence.json');
   await page.goto(base+'product/'+hash);await page.reload();await ready('fiscal-evidence');
   await page.locator('#public-fiscal-organizations[data-ready=unavailable]').waitFor({timeout:22000});
   assert.equal(await org.getByRole('link').count(),0);await table.waitFor();assert.equal(await reportRows.count(),2);
   mock.delete('web/nursing-chain-evidence.json');
   await page.goto(base+'product/?utm_source=fiscal_qa'+hash);await ready('fiscal-evidence');await table.waitFor();
  }
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  console.log(JSON.stringify({affiliationJourney:true,width,assigned,group:gr.id,first:gr.ccn,dates:[f.start,f.end],unassignedAndUnavailable:width===390||width===1440,unassignedFixture:noGroup.ccn}));
 }
 const p=page.getByLabel('Exact public comparison link');const link=new URL(await p.inputValue());assert.equal(link.search,'');assert.equal(link.hash,hash);
 const cells=await regulatory.first().locator('td').allTextContents();assert.deepEqual(cells.slice(3,-1),f.counts[0]);assert(cells.at(-1).includes(f.latestLabel));
 if(f.counts[1])assert.deepEqual((await regulatory.last().locator('td').allTextContents()).slice(3,-1),f.counts[1]);
 const csvPromise=page.waitForEvent('download',{timeout:10000});await table.getByRole('button',{name:'Export fiscal-period regulatory context CSV',exact:true}).click();const csv=parse(require('node:fs').readFileSync(await (await csvPromise).path(),'utf8')), hdr=csv.shift();
 assert.equal(csv.length,2);const at=k=>{const i=hdr.indexOf(k);assert(i>=0,k);return i};
 for(let i=0;i<csv.length;i++){const row=csv[i], [state,ccn,key]=f.rows[i].split(':');assert.equal(row[at('state')],state);assert.equal(row[at('ccn')],ccn);assert.equal(row[at('report_key')],key);assert.equal(row[at('period_begin')],f.start);assert.equal(row[at('period_end')],f.end);
 const u=new URL(row[at('exact_report_url')]);assert.equal(u.search,'');assert.equal(new URLSearchParams(u.hash.split('?')[1]).get('return'),hash);
 }
 const coverage=f.rows.map((key,i)=>key+':'+csv[i][at('retained_evidence_state')]).join(' | ');
 const detailRows=await exportDetails(page,table,f,f.fx,coverage,f.fx.per.flat());
 const origLink=new URL(csv[0][at('latest_exact_row')]);assert.equal(origLink.search,'');const origArgs=new URLSearchParams(origLink.hash.split('?')[1]);assert.equal(origArgs.get(f.source==='hospital'?'ordinal':'position'),f.latest);assert.equal(origArgs.get('fiscal_return'),hash);
 if(f.source==='hospital'){assert.equal(csv[0][at('latest_source_date')],'2025-01-07');assert.equal(csv[1][at('latest_exact_row')],'');assert.equal(csv[1][at('retained_evidence_state')],'no_rows_in_period')}
 else {assert.equal(csv[0][at('latest_source_date')],'2024-06-14');assert.equal(csv[1][at('latest_source_date')],'2024-12-31')}
 await regulatory.first().getByRole('link',{name:f.latestLabel,exact:false}).click();await ready(f.finding);
 if(f.source==='hospital')assert((await page.locator('main').innerText()).match(/not a deficiency/i));
 const reportBack=page.getByRole('link',{name:'Back to cost report '+f.report,exact:true});await reportBack.click();await ready('historical-report');
 const returnLink=page.locator('main a').filter({hasText:/back to (the )?(exact |fiscal |report |public )*(comparison|results|list)/i});
 const direct=page.locator('main a').and(page.locator('a[href='+JSON.stringify(hash)+']'));
 assert((await direct.count())>0,'missing selected fiscal comparison return '+await returnLink.allTextContents());
 await direct.first().click();await ready('fiscal-evidence');await table.waitFor();assert.equal(new URL(page.url()).hash,hash);
 if(width===390||width===1440){await page.goto(base+'product/'+hash.replace(encodeURIComponent(f.edition),'0'.repeat(f.edition.length)));await ready('error');assert.equal(await table.count(),0)}
 if(f.source==='nursing'&&(width===390||width===1440)){
  mock.add(f.fx.root+'shards/AZ-3.json');if(width===1440)mock.add(f.fx.root+'shards/AZ-7.json');
  await page.goto(base+'product/'+hash);await page.reload();await ready('fiscal-evidence');await table.waitFor();
  assert.equal(await table.getByText('Source not verified',{exact:true}).count(),width===390?1:2);
  if(width===390)await exportDetails(page,table,f,f.fx,f.rows[0]+':rows_in_period | '+f.rows[1]+':unavailable',f.fx.per[0]);
  else assert.equal(await table.getByRole('button',{name:'Export retained in-period evidence rows CSV',exact:true}).count(),0);
  mock.clear();
 }
 evidence.push([width,f.source,detailRows,csv.map(r=>r[at('retained_evidence_state')]),f.fx.per.map(r=>r.length)]);console.log(JSON.stringify(evidence.at(-1)))
 }
 assert.deepEqual(errors,[]);
} finally {await ctx.close()}
}
console.log(JSON.stringify({verified:true,ref,chrome:b.version(),assets:v,journeys:evidence.length,source:'candidate product assets; all hashed data fetched read-only from verified public production'}));
}finally{await b.close()}
})().catch(e=>{console.error(e.stack);process.exitCode=1});
