
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="79aa0c23113d22f726c7c1c7c4d0b77f1a93ff6d", pins={"product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d","product/index.html":"27cb5376c44ed2a7622173e20342b29095cf241b","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"99ef071798b0a283a0097ba912cd525b29bad598"};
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
async function exportDetails(page,table,f,fx,coverage,expected,selection){
 const download=page.waitForEvent('download',{timeout:10000});await table.getByRole('button',{name:selection?'Download selected report evidence CSV':'Export retained in-period evidence rows CSV',exact:true}).click();
 const got=await download;if(selection)assert.equal(got.suggestedFilename(),selection.filename);const data=parse(require('node:fs').readFileSync(await got.path(),'utf8')), hdr=data.shift(), key=k=>{const i=hdr.indexOf(k);assert(i>=0,k);return i};
 assert.equal(data.length,expected.length);assert.deepEqual(hdr.slice(-fx.fields.length),fx.fields);
 for(let j=0;j<data.length;j++){
  const row=data[j],e=expected[j];
  for(const [k,v] of Object.entries({form:f.source,state:e.state,ccn:e.ccn,report_key:e.report,period_begin:f.start,period_end:f.end,source_family:e.family,source_dataset:e.dataset,source_sha256:e.sha,regulatory_manifest_sha256:fx.man,retained_position:e.position?String(e.position):'',compare_source_coverage:coverage}))assert.equal(row[key(k)],v,k);
  assert.deepEqual(row.slice(-fx.fields.length),e.row.map(csvLiteral));if(selection){assert.equal(row[key('observation_filter')],selection.label);assert.match(row[key('export_scope')],/all matching verified rows across pages/)}else assert(!hdr.includes('observation_filter'));
  const src=new URL(row[key('original_evidence_url')]), report=new URL(row[key('exact_report_url')]);for(const x of [src,report]){assert.equal(x.search,'');assert.equal(x.pathname,'/FacilitySignal/product/');}
  const [view,q]=src.hash.split('?'),query=new URLSearchParams(q);assert.equal(view,'#'+f.finding);assert.equal(query.get('ccn'),e.ccn);assert.equal(query.get('state'),e.state);assert.equal(query.get('fiscal_report'),e.report);assert(query.get('fiscal_return').startsWith('#fiscal-evidence?'));
  if(e.ordinal)assert.equal(query.get('ordinal'),String(e.ordinal));else{assert.equal(query.get('position'),String(e.position));assert.equal(query.get('family'),e.family);}
  assert.equal(new URLSearchParams(report.hash.split('?')[1]).get('report'),e.report);
 }
 return data.length;
}

(async()=>{
for(const f of cases){
 f.fx=await detailFixture(f);
 const h=f.source==='hospital';
 f.money='web/'+(h?'cms-hospital-fy2024/property-periods.json':'cms-snf-expenses/statement.json');
 const money=await file(live+f.money);assert.equal(money.status,200);assert.equal(sha(money.body),f.edition.split('.')[1]);
 f.mr=JSON.parse(money.body).records;
}
const qualityPath='web/cms-hospital-general/', qm0=await file(live+qualityPath+'manifest.json');assert.equal(qm0.status,200);assert.equal(sha(qm0.body),'f6f2d93bd0e8d22a595f2b0acd032df26050e8da897918a8c1af63c910bf0801');const qm=JSON.parse(qm0.body);const qshard=await file(live+qualityPath+'shards/AZ.json');assert.equal(qshard.status,200);assert.equal(sha(qshard.body),qm.shards.AZ.sha256);const qrows=JSON.parse(qshard.body).rows;
const v={}; for(const [p,h] of Object.entries(pins)){const r=await file(raw+p);assert.equal(r.status,200,p);assert.equal(git(r.body),h,p);v[p]=sha(r.body)}
assert.equal(v['product/product.js'],'b547f871b3891e92e4319915effd698921a9147a96d253eae6225e7cc03015fc');assert.equal(v['product/index.html'],'2672e77998709b89604b8f90f53aad64eff133f546f38a34cb57b7a965e56b07');const html=(await file(raw+'product/index.html')).body.toString();for(const p of ['client.css','product.css','product.js'])assert(html.includes(p+'?v='+v['product/'+p].slice(0,16)));
const livePins=['product/index.html','product/product.js','product/product.css','product/client.css'];const liveCheck={}; for(const name of livePins){const a=await file(live+name);assert.equal(a.status,200);liveCheck[name]=sha(a.body)}
console.log(JSON.stringify({liveCheck}));
const b=await chromium.launch({...(process.env.BROWSER_EXECUTABLE ? {executablePath:process.env.BROWSER_EXECUTABLE} : {}),chromiumSandbox:true});
try{const evidence=[];
for(const width of [390,1440]){
const ctx=await b.newContext({viewport:{width,height:900},acceptDownloads:true});
try{
 const page=await ctx.newPage(),errors=[],failed=[],requested=[];const mock=new Set();page.on('pageerror',e=>errors.push(String(e)));
 await ctx.route('**/*',async route=>{const u=new URL(route.request().url());requested.push(u.pathname);const p=u.pathname.replace(/^\/FacilitySignal\//,'').replace(/^product\/$/,'product/index.html');
 if(u.origin!=='http://localhost:8120'||!u.pathname.startsWith('/FacilitySignal/')||(!pins[p]&&!p.startsWith('web/'))){await route.abort();return}
 try{if(mock.has(p)){await route.fulfill({status:503,body:'fixture source unavailable',contentType:'text/plain'});return}const f=await file((pins[p]?raw:live)+p);if(f.status!==200)failed.push([p,f.status]);await route.fulfill({status:f.status,body:f.body,contentType:p.endsWith('.js')?'application/javascript':p.endsWith('.css')?'text/css':p.endsWith('.json')?'application/json':'text/html'})}
 catch(e){failed.push([p,String(e)]);await route.abort()}
 });
 const ready=s=>page.locator('main[data-ready="'+s+'"]').waitFor({state:'visible',timeout:22000});
 for(const f of cases){
 const hash='#fiscal-evidence?'+new URLSearchParams({source:f.source,edition:f.edition,reports:f.rows.join('|')});
 await page.goto(base+'product/?utm_source=fiscal_qa'+hash);try{await ready('fiscal-evidence')}catch(e){throw Error((await page.locator('main').innerText()).slice(0,950)+' failures '+JSON.stringify(failed)+' '+e)}
 const table=page.locator('#public-fiscal-regulatory[data-ready=true]');await table.waitFor({timeout:22000});
 const reportRows=page.locator('#public-fiscal-exact-reports tbody tr'), regulatory=page.locator('#public-fiscal-regulatory-rows tbody tr');assert.equal(await reportRows.count(),2);assert.equal(await regulatory.count(),2);
 const ob=page.locator('#public-fiscal-observation-browser'), record=ob.locator('#public-fiscal-observation-records tbody tr');
 const choose=ob.locator('select[name=fiscal_observation_report]'), type=ob.locator('select[name=fiscal_observation_kind]');
 const liveStatus=ob.getByRole('status'), next=ob.getByRole('button',{name:'Next observation page',exact:true}),previous=ob.getByRole('button',{name:'Previous observation page',exact:true});
 assert.equal(await ob.locator('#public-fiscal-observation-records').count(),0);
 await ob.locator('summary').press('Enter');await record.first().waitFor({timeout:15000});
 const seq=async expected=>{
  assert.equal(await record.count(),expected.length);
  for(let j=0;j<expected.length;j++){
   const e=expected[j], cells=await record.nth(j).locator('td').allTextContents(),id=String(e.ordinal||e.position);
   assert.equal(cells[0],f.source==='hospital'?e.row[2]:e.row[0]);assert.equal(cells[3],id);
   assert.equal(cells[1],f.source==='hospital'?(e.type==='memo'?'Memo (not a citation)':'Tag row'):(e.family==='health_citations'?'Health citation':'Fire and emergency citation'));
   assert.equal(cells[2],f.source==='hospital'?(e.type==='memo'?'Not a citation':e.row[4]||'Not reported'):(e.row[2]||'Not reported'));
   const href=await record.nth(j).getByRole('link').getAttribute('href'), [view,raw]=href.split('?'), q=new URLSearchParams(raw);
   assert.equal(view,'#'+f.finding);assert.equal(q.get('ccn'),e.ccn);assert.equal(q.get('state'),e.state);assert.equal(q.get('fiscal_report'),e.report);
   assert.equal(q.get(f.source==='hospital'?'ordinal':'position'),id);if(f.source==='nursing')assert.equal(q.get('family'),e.family);
   assert.equal(q.get('fiscal_return'),hash);
  }
 };

 const tagCmp=page.locator('#public-fiscal-exact-tag-comparison'), tagRows=tagCmp.locator('#public-fiscal-exact-tag-rows tbody tr');
 const tagOpt=tagCmp.locator('select[name=fiscal_exact_compare_tag]');
 const tagName={health_citations:'Nursing health citation',fire_citations:'Nursing fire and emergency citation'};
 const tagExpected=per=>[...new Set(per.flat().map(x=>tagName[x.family]+' · '+x.row[2]))].sort();
 const tagCsv=async(family,tag,availability)=>{
  const csvWait=page.waitForEvent('download');
  await tagCmp.getByRole('button',{name:'Download exact tag comparison CSV'}).click();
  const got=await csvWait;assert.equal(got.suggestedFilename(),'facilitysignal-nursing-exact-fiscal-tag-comparison.csv');
  const data=parse(require('node:fs').readFileSync(await got.path(),'utf8'));assert.deepEqual(data.shift(),['source_family','exact_reported_tag','state','ccn','report_key','period_begin','period_end','source_verification','matched_retained_rows','regulatory_manifest_sha256','latest_exact_source_row_url','exact_tag_comparison_url']);
  assert.equal(data.length,2);
  const url=new URL(await tagCmp.locator('input[type=url]').inputValue()),tagQ=new URLSearchParams(url.hash.split('?')[1]);
  assert.equal(url.search,'');assert.equal(tagQ.get('tag_family'),family);assert.equal(tagQ.get('tag'),tag);
  for(let i=0;i<2;i++){
   assert.equal(data[i][11],url.href);
   const [state,ccn,key]=f.rows[i].split(':'),all=f.fx.per[i].filter(x=>x.family===family&&x.row[2]===tag), row=data[i],live=await tagRows.nth(i).locator('td').allTextContents();
   assert.deepEqual(row.slice(0,10),[family,tag,state,ccn,key,f.start,f.end,availability[i]?'rows_in_period':'unavailable',availability[i]?String(all.length):'',f.fx.man]);
   assert.equal(live[3],availability[i]?String(all.length):'Not established');
   if(availability[i]&&all.length){const u=new URL(row[10]);assert.equal(u.search,'');const [view,p]=u.hash.split('?'),q=new URLSearchParams(p);assert.equal(view,'#nursing-finding');for(const [k,v] of Object.entries({state,ccn,position:String(all[0].position),family,fiscal_report:key,fiscal_return:url.hash}))assert.equal(q.get(k),v)}
   else assert.equal(row[10],'');
  }
 };
 if(f.source==='hospital'){
  await tagCmp.locator('summary').press('Enter');
  assert.equal(await tagOpt.count(),0);
  assert.match(await tagCmp.innerText(),/No verified tagged rows/);
  console.log(JSON.stringify({tagMemoExcluded:true,width}));
 }else{
  await tagCmp.locator('summary').press('Enter');assert.equal(await tagRows.count(),0);
  assert.deepEqual((await tagOpt.locator('option').allTextContents()).slice(1).sort(),tagExpected(f.fx.per));
  const first='F0600',firstLabel=tagName.health_citations+' · '+first;
  await tagOpt.selectOption({label:firstLabel});await tagCsv('health_citations',first,[true,true]);
  if(width===390||width===1440){
   await tagRows.first().getByRole('link',{name:'Open latest matching row'}).click();await ready(f.finding);
   await page.goBack();await ready('fiscal-evidence');await tagRows.first().waitFor();
   assert.equal(await tagOpt.locator('option:checked').textContent(),firstLabel);
  }
  const fire=f.fx.per[0].find(x=>x.family==='fire_citations').row[2];
  await tagOpt.selectOption({label:tagName.fire_citations+' · '+fire});await tagCsv('fire_citations',fire,[true,true]);
  console.log(JSON.stringify({sameTagComparison:true,width,health:first,fire,exactOptions:tagExpected(f.fx.per).length}));
 }
 const group=f.fx.per[0];
 const downloadBtn=ob.getByRole('button',{name:'Download selected report evidence CSV',exact:true});
 const scoped=async (i,rows,kind,label)=>{const k=f.rows[i];if(!rows.length){assert(await downloadBtn.isDisabled());return 0}const [st,id,report]=k.split(':');return exportDetails(page,ob,f,f.fx,k+':rows_in_period',rows,{label,filename:'facilitysignal-'+f.source+'-'+st+'-'+id+'-report-'+report+'-'+kind+'-regulatory.csv'})};
 await seq(group.slice(0,10));
 if(group.length>10){await next.click();await seq(group.slice(10));assert.equal(await scoped(0,group,'all','All observation types'),12);assert(await next.isDisabled());await previous.click();await seq(group.slice(0,10));}
 const subset=f.source==='hospital'?'memo':'fire_citations';
 await type.selectOption(subset);const filtered=group.filter(x=>f.source==='hospital'?x.type==='memo':x.family===subset);
 await seq(filtered); assert.equal(await scoped(0,filtered,subset,f.source==='hospital'?'Memo rows':'Fire and emergency citation rows'),filtered.length);
 if(f.source==='hospital'){await type.selectOption('tag');await liveStatus.getByText('No observations of this type in the verified fiscal-date window.',{exact:true}).waitFor();assert.equal(await record.count(),0);assert(await downloadBtn.isDisabled());await type.selectOption('memo');await seq(filtered);}
 await choose.selectOption(f.rows[1].split(':')[2]);await type.selectOption('all');await seq(f.fx.per[1]);assert.equal(await scoped(1,f.fx.per[1],'all','All observation types'),f.fx.per[1].length);
 if(!f.fx.per[1].length)assert.match(await liveStatus.innerText(),/No dated rows in this retained edition/);
 await choose.selectOption(f.rows[0].split(':')[2]);
 await type.selectOption(f.source==='hospital'?'memo':'all');
 if(group.length>10)await next.click();
 const selectedPage=f.source==='hospital'?filtered:group.slice(10);
 await seq(selectedPage);const opening=record.first().getByRole('link');await opening.focus();await opening.press('Enter');await ready(f.finding);
 await page.goBack();await page.waitForURL(u=>u.hash===hash);await ready('fiscal-evidence');
 await record.first().waitFor();assert.equal(await choose.inputValue(),f.rows[0].split(':')[2]);assert.equal(await type.inputValue(),f.source==='hospital'?'memo':'all');await seq(selectedPage);
 assert.equal((new URL(page.url())).search,'?utm_source=fiscal_qa');assert((await page.getByLabel('Exact public comparison link').inputValue()).endsWith(hash));
 await ob.locator('summary').press('Enter');await record.first().waitFor({state:'detached'});
 console.log(JSON.stringify({observationBrowser:true,width,source:f.source,verifiedRows:f.fx.per.map(a=>a.length),filteredRows:filtered.length,backState:true}));
 const p=page.getByLabel('Exact public comparison link');const link=new URL(await p.inputValue());assert.equal(link.search,'');assert.equal(link.hash,hash);
 const cells=await regulatory.first().locator('td').allTextContents();assert.deepEqual(cells.slice(3,-1),f.counts[0]);assert(cells.at(-1).includes(f.latestLabel));
 if(f.counts[1])assert.deepEqual((await regulatory.last().locator('td').allTextContents()).slice(3,-1),f.counts[1]);
 const csvPromise=page.waitForEvent('download',{timeout:10000});await table.getByRole('button',{name:'Export fiscal-period regulatory context CSV',exact:true}).click();const csv=parse(require('node:fs').readFileSync(await (await csvPromise).path(),'utf8')), hdr=csv.shift();
 assert.equal(csv.length,2);const at=k=>{const i=hdr.indexOf(k);assert(i>=0,k);return i};
 for(let i=0;i<csv.length;i++){const row=csv[i], [state,ccn,key]=f.rows[i].split(':');assert.equal(row[at('state')],state);assert.equal(row[at('ccn')],ccn);assert.equal(row[at('report_key')],key);assert.equal(row[at('period_begin')],f.start);assert.equal(row[at('period_end')],f.end);
 const u=new URL(row[at('exact_report_url')]);assert.equal(u.search,'');assert.equal(new URLSearchParams(u.hash.split('?')[1]).get('return'),hash);
 }
 const brief=page.locator('#public-fiscal-evidence-brief'), pick=brief.getByRole('combobox'), fileBrief=brief.getByRole('button',{name:'Download evidence brief CSV'});
 await brief.waitFor();assert.equal(await fileBrief.count(),0);
 const runBrief=async(on,rg)=>{
  const h=f.source==='hospital', idx=h?5:2, id=h?'salaries':'plant';
  await pick.selectOption(id);
  const dl=page.waitForEvent('download');await fileBrief.click();const doc=await dl;
  assert.equal(doc.suggestedFilename(),'facilitysignal-'+f.source+'-'+id+'-public-evidence-brief.csv');
  const data=parse(require('node:fs').readFileSync(await doc.path(),'utf8')), fields=data.shift();
  assert.equal(data.length,2);const get=(r,key)=>{const i=fields.indexOf(key);assert(i>=0,key);return r[i];};
  assert.equal(fields.length,new Set(fields).size);
  for(let i=0;i<2;i++){
   const [state,ccn,report]=f.rows[i].split(':'), r=data[i], raw=f.mr.find(z=>z[0][0]===report);
   assert(raw);assert.deepEqual(raw[0],[report,ccn,state,f.start,f.end]);
   const x=raw[1][idx],value=x===null?'':String(Number(x)),state0=!h&&(raw[2]&(1<<idx))?'split_category_withheld':x===null?'not_reported':Number(x)===0?'reported_zero':Number(x)>0?'reported_positive':'reported_negative';
   for(const [key,want] of Object.entries({state,ccn,report_key:report,period_begin:f.start,period_end:f.end,
    measure_id:id,amount_usd:on?value:'',amount_state:on?state0:'source_not_verified',
    accounting_projection_sha256:on?f.edition.split('.')[1]:'',regulatory_manifest_sha256:f.fx.man,
    regulatory_coverage:rg?csv[i][at('retained_evidence_state')]:'unavailable',
    latest_regulatory_source_date:rg?csv[i][at('latest_source_date')]:'',latest_exact_source_row_url:rg?csv[i][at('latest_exact_row')]:'',exact_cost_report_url:csv[i][at('exact_report_url')]}))assert.equal(get(r,key),want,key);
   for(const key of ['exact_comparison_url','exact_cost_report_url'])assert.equal(new URL(get(r,key)).search,'');
   assert.equal(new URL(get(r,'exact_comparison_url')).hash,hash);
   for(const [j,field] of (h?['hospital_survey_keys','hospital_tag_rows','hospital_memo_rows','hospital_unkeyed_rows']:['nursing_health_citation_rows','nursing_fire_citation_rows']).entries()){
    const col=(h?['Reported survey keys','Tag rows','Memo rows','Rows without a full key']:['Health citation rows','Fire and emergency citation rows'])[j];assert.equal(get(r,field),rg?csv[i][at(col)]:'');
   }
   if(h&&i===0&&rg)assert.equal(get(r,'latest_regulatory_row_kind'),'hospital_memo_not_a_citation');
  }
  return data.map(r=>[get(r,'ccn'),get(r,'amount_usd'),get(r,'amount_state'),get(r,'regulatory_coverage')]);
 };
 const brData=await runBrief(true,true);if(f.source==='hospital')assert(brData.every(x=>Number(x[1])>0),'requires actual nonzero hospital amounts');console.log(JSON.stringify({integratedBrief:true,width,source:f.source,data:brData}));
 const coverage=f.rows.map((key,i)=>key+':'+csv[i][at('retained_evidence_state')]).join(' | ');
 const detailRows=await exportDetails(page,table,f,f.fx,coverage,f.fx.per.flat());

 const qpanel=page.locator('#public-fiscal-hospital-quality');
 if(f.source==='hospital'){
  const sourceRequests=()=>requested.filter(x=>x.includes('/'+qualityPath)).length;
  assert.equal(sourceRequests(),0,'quality should load only on explicit request');
  assert.equal(await qpanel.getAttribute('data-ready'),'idle');
  await qpanel.getByRole('button',{name:'Load exact hospital quality evidence',exact:true}).press('Enter');
  const qtable=qpanel.locator('#public-fiscal-hospital-quality-rows tbody tr');
  await qtable.first().waitFor();assert.equal(await qtable.count(),2);assert.equal(sourceRequests(),2);
  const down=page.waitForEvent('download'),qb=qpanel.getByRole('button',{name:'Download verified hospital quality source rows'});
  await qb.click();const qd=await down;
  assert.equal(qd.suggestedFilename(),'facilitysignal-hospital-fiscal-quality-context.csv');
  const data=parse(require('node:fs').readFileSync(await qd.path(),'utf8')),head=data.shift();
  assert.deepEqual(head.slice(11),qm.source.fields.map(f=>f.field));assert.equal(data.length,2);
  for(let i=0;i<2;i++){
   const [state,ccn,key]=f.rows[i].split(':'),x=qrows.find(r=>r[1]===ccn&&r[2]===state);assert(x);
   const expectedScope=f.rows.map(k=>k+':Verified source row').join(' | ');
   assert.deepEqual(data[i].slice(0,10),[qm.source.release,qm.source.source_sha256,sha(qm0.body),String(x[0]),state,ccn,key,f.start,f.end,expectedScope]);
   assert.deepEqual(data[i].slice(11),x[3].map(csvLiteral));
   const qs=await qtable.nth(i).locator('td').allTextContents();
   assert.deepEqual(qs.slice(1),[key,'Verified source row',x[3][11].trim(),x[3][12]||'Not reported (blank)',qm.source.release,String(x[0])]);
   const u=new URL(data[i][10]);assert.equal(u.search,'');assert.equal(u.pathname,'/FacilitySignal/product/');
   const [view,p]=u.hash.split('?'),args=new URLSearchParams(p);assert.equal(view,'#facility');assert.equal(args.get('source'),'hospital');assert.equal(args.get('state'),state);assert.equal(args.get('ccn'),ccn);assert.equal(args.get('return'),hash);
   assert.equal(await qtable.nth(i).getByRole('link').getAttribute('href'),u.hash);
  }
  console.log(JSON.stringify({qualityContext:true,width,rows:2,fields:37,lazy:true}));
 }else assert.equal(await qpanel.count(),0);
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
 if(f.source==='hospital'&&(width===390||width===1440)){
  mock.add(qualityPath+(width===390?'shards/AZ.json':'manifest.json'));
  await page.reload();await ready('fiscal-evidence');await table.waitFor();
  await qpanel.getByRole('button',{name:'Load exact hospital quality evidence'}).click();
  await page.locator('#public-fiscal-hospital-quality[data-ready=unavailable]').waitFor();
  assert.equal(await qpanel.getByText('Source not verified',{exact:true}).count(),2);
  assert(await qpanel.getByRole('button',{name:'Download verified hospital quality source rows'}).isDisabled());
  assert.equal(await regulatory.count(),2);
  mock.clear();
  console.log(JSON.stringify({qualityUnavailable:true,width}));
 }
 if(width===390||width===1440){await page.goto(base+'product/'+hash.replace(encodeURIComponent(f.edition),'0'.repeat(f.edition.length)));await ready('error');assert.equal(await table.count(),0)}
 if(f.source==='nursing'&&(width===390||width===1440)){
  mock.add(f.fx.root+'shards/AZ-3.json');if(width===1440)mock.add(f.fx.root+'shards/AZ-7.json');
  await page.goto(base+'product/'+hash);await page.reload();await ready('fiscal-evidence');await table.waitFor();
  assert.equal(await table.getByText('Source not verified',{exact:true}).count(),width===390?1:2);
  await ob.locator('summary').press('Enter');
  await choose.selectOption(f.rows[1].split(':')[2]);
  await liveStatus.getByText('This report’s regulatory source could not be verified. No substitute observations shown.',{exact:true}).waitFor();
  assert.equal(await record.count(),0);
  assert(await downloadBtn.isDisabled());
  await tagCmp.locator('summary').press('Enter');
  if(width===390){
   assert.deepEqual((await tagOpt.locator('option').allTextContents()).slice(1).sort(),tagExpected([f.fx.per[0]]));
   await tagOpt.selectOption({label:tagName.health_citations+' · F0600'});await tagCsv('health_citations','F0600',[true,false]);
  }else{assert.equal(await tagOpt.count(),0);assert.equal(await tagCmp.getByRole('button',{name:'Download exact tag comparison CSV'}).count(),0);}
  console.log(JSON.stringify({tagAvailabilityHandled:true,width}));
  console.log(JSON.stringify({unavailableFailClosed:true,width,coverage:width===390?'partial':'none'}));
  if(width===390)await exportDetails(page,table,f,f.fx,f.rows[0]+':rows_in_period | '+f.rows[1]+':unavailable',f.fx.per[0]);
  else assert.equal(await table.getByRole('button',{name:'Export retained in-period evidence rows CSV',exact:true}).count(),0);
  mock.clear();
 }
 if(width===390||width===1440){
  if(width===390)mock.add(f.money);
  else {
   for(const key of f.rows){const [state,ccn]=key.split(':');const k=state+'-'+([...ccn].reduce((i,c)=>i+c.charCodeAt(0),0)%8);mock.add(f.fx.root+'shards/'+k+'.json');}
  }
  await page.goto(base+'product/'+hash);await page.reload();await ready('fiscal-evidence');
  await brief.waitFor();const out=await runBrief(width!==390,width===390);
  console.log(JSON.stringify({briefFailClosed:true,width,source:f.source,data:out}));
  mock.clear();
 }
 if(f.source==='nursing'){
  const left=f.mr.find(r=>r[2]&&f.mr.some(z=>z[0][2]===r[0][2]&&z[0][1]!==r[0][1]&&z[0][3]===r[0][3]&&z[0][4]===r[0][4]));
  assert(left,'Needs a real split-state case');
  const right=f.mr.find(z=>z[0][2]===left[0][2]&&z[0][1]!==left[0][1]&&z[0][3]===left[0][3]&&z[0][4]===left[0][4]);
  const pair=[left,right].map(({0:[key,ccn,state]})=>state+':'+ccn+':'+key);
  const targeted='#fiscal-evidence?'+new URLSearchParams({source:'nursing',edition:f.edition,reports:pair.join('|')});
  await page.goto(base+'product/'+targeted);await ready('fiscal-evidence');await brief.waitFor();const field=['buildings','equipment','plant','laundry','housekeeping'].find((_,i)=>left[2]&(1<<i));assert(field);await pick.selectOption(field);
  const dl=page.waitForEvent('download');await fileBrief.click();const got=await dl;
  const out=parse(require('node:fs').readFileSync(await got.path(),'utf8'));const keys=out.shift(),i=keys.indexOf('amount_state'),j=keys.indexOf('amount_usd');
  assert.equal(out[0][i],'split_category_withheld');assert.equal(out[0][j],'');
  console.log(JSON.stringify({nursingSplitWithheld:true,width,pair,field}));
 }
 evidence.push([width,f.source,detailRows,csv.map(r=>r[at('retained_evidence_state')]),f.fx.per.map(r=>r.length)]);console.log(JSON.stringify(evidence.at(-1)))
 }
 assert.deepEqual(errors,[]);
} finally {await ctx.close()}
}
console.log(JSON.stringify({verified:true,ref,chrome:b.version(),assets:v,journeys:evidence.length,source:'candidate product assets; all hashed data fetched read-only from verified public production'}));
}finally{await b.close()}
})().catch(e=>{console.error(e.stack);process.exitCode=1});
