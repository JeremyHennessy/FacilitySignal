const BASE="66bfbc39fffb4672862ed7b032e32407f4a55196";
function transform(s){
const a=' // The cycle loader validates the pinned source and its exact directory association.';
const extra=String.raw` for(const axis of nursingCorrectionDateAxes){
  const [family,field]=axis,[source,sha,association,,fields]=nursingRegulatorySources[family];
  const rows=reg?.records[family]??null,index=fields.indexOf(field),kind=family==="health_citations"?"Health":"Fire and emergency";
  const dates=rows?.map(row=>row[index]).filter(fiscalDate)??[];
  const latest=dates.reduce((best,date)=>!best||date>best?date:best,null);
  const evidence=nursingRegulatoryLinks[association]+"; reported correction date only. Not verified remediation, inspection date, enforcement closure or present-day compliance.";
  const opts={regulatory_source:family,regulatory_focus:1,nursing_chronology:1,nc_axis:nursingDateAxisKey(axis),return:nursingBriefHref(r,"facility-brief")};
  const routeFor=(date)=>nursingBriefHref(r,"facility",{...opts,nc_from:date||"",nc_to:date||""});
  const countState=rows===null?"source_unavailable":!rows.length?"no_retained_rows":dates.length?"retained":"reported_zero";
  const dateState=rows===null?"source_unavailable":!rows.length?"no_retained_rows":latest?"reported":"date_not_reported";
  put("Reported correction evidence",kind+" finding rows with a reported correction date",rows?.length?dates.length:null,"source rows",countState,reg?.manifest.release??sourcePins.nursing[1],source,sha,evidence,family,routeFor(null));
  put("Reported correction evidence",kind+" latest reported correction date",latest,"reported correction date",dateState,reg?.manifest.release??sourcePins.nursing[1],source,sha,evidence,field,routeFor(latest));
 }
`;
const e="x.reference,new URL(x.href,base).href])];";
if(s.split(a).length!==2||s.split(e).length!==2)throw Error("baseline drift");return s.replace(a,()=>extra+a).replace(e,()=>'x.reference,new URL(x.href,x.section==="Reported correction evidence"?location.origin+location.pathname:base).href])];');
}
const {chromium}=require(process.env.PLAYWRIGHT_MODULE);
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"85257d7a521d35d0f7f8ed2fe8e9bf0907ff2e25","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"cd915b53306552027240daf52eaa96f8040272b4"};
const raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+BASE+'/',live='https://jeremyhennessy.github.io/FacilitySignal/', origin='http://localhost:8120/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const cache=new Map(),get=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(25000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function csv(s){let out=[],row=[],v='',q=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(q&&s[i+1]==='"'){v+=c;i++}else q=!q}else if(!q&&c===','){row.push(v);v=''}else if(!q&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!q&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!q&&!row.length&&!v);return out}
(async()=>{
const assets={};for(const [p,pin] of Object.entries(pins)){const o=await get(raw+p);assert.equal(o.status,200);assert.equal(git(o.body),pin);assets[p]=o.body;}
const js='product/product.js',html='product/index.html';
const newJs=Buffer.from(transform(assets[js].toString())),newHtml=Buffer.from(assets[html].toString().replace('product.js?v='+sha(assets[js]).slice(0,16),'product.js?v='+sha(newJs).slice(0,16)));
assert(!newHtml.equals(assets[html]));new(require('node:vm').Script)(newJs.toString());
console.log('RESULT_PINS '+JSON.stringify({stamp:sha(newJs).slice(0,16),js:git(newJs),html:git(newHtml)}));

const dPin='36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce',mPin='509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948';
const g=async(path,pin)=>{const x=await get(live+path);assert.equal(x.status,200,path);assert.equal(sha(x.body),pin,path);return JSON.parse(x.body)};
const dir=await g('web/public-directory/nursing.json',dPin),mf=await g('web/cms-nursing-regulatory/manifest.json',mPin), expected=[];
for(const [state,ccn] of [['NY','335148'],['AZ','035070']]){
 assert.equal(dir.records.filter(x=>x.state===state&&x.ccn===ccn).length,1);
 const bucket=state+'-'+([...ccn].reduce((s,v)=>s+v.charCodeAt(0),0)%8),path='web/cms-nursing-regulatory/shards/'+bucket+'.json';
 const rows=(await g(path,mf.shards[bucket].sha256)).records[ccn], by=[];
 for(const [family,label] of [['health_citations','Health'],['fire_citations','Fire and emergency']]){
  const i=mf.sources[family].fields.indexOf('reported_correction_date');
  const ds=rows[family].map(row=>row[i]).filter(d=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&!isNaN(Date.parse(d))&&new Date(d+'T00:00:00Z').toISOString().slice(0,10)===d).sort();
  by.push({family,label,count:ds.length,all:rows[family].length,date:ds.at(-1)||'',sha:mf.sources[family].source_sha256});
 }
 expected.push({state,ccn,path,by});
}
const shared='#compare?'+new URLSearchParams({providers:expected.map(x=>['nursing',x.state,x.ccn,dPin].join(':')).join('|')});
const url=origin+'product/?utm_source=test'+shared;
const browser=await chromium.launch({executablePath:process.env.BROWSER_EXECUTABLE,headless:true});const widths=[];
try{
for(const width of [360,390,768,1024,1440,1920,2560,3440]){
 const fail=width===360, ctx=await browser.newContext({viewport:{width,height:900},acceptDownloads:true}),page=await ctx.newPage(),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await ctx.route(origin+'**',async r=>{
  let n=new URL(r.request().url()).pathname.slice('/FacilitySignal/'.length);n=n==='product/'?html:n;
  const local=n===js?newJs:n===html?newHtml:assets[n];
  if(local)return r.fulfill({status:200,contentType:n.endsWith('.js')?'text/javascript':n.endsWith('.css')?'text/css':'text/html',body:local});
  if(fail&&n===expected[0].path)return r.fulfill({status:503,body:'test only'});
  const o=n.startsWith('web/')?await get(live+n):{status:404,body:''};
  return r.fulfill({status:o.status,contentType:'application/json',body:o.body});
 });
 await page.goto(url);
 for(const [i,x] of expected.entries()){
  const table=page.locator('#portfolio-brief-nursing-'+x.state+'-'+x.ccn);try{await table.waitFor({timeout:25000})}catch(e){console.log('PAGE '+(await page.locator('main').innerText()).slice(0,3000),errors);throw e}
  const corr=table.getByRole('row').filter({hasText:'Reported correction evidence'});
  assert.equal(await corr.count(),4);
  if(fail&&i===0)assert.equal(await corr.getByText('Source unavailable or not verified',{exact:true}).count(),8);
  else for(const row of x.by){
   const metric=corr.getByRole('cell',{name:row.label+' latest reported correction date',exact:true});
   const parent=corr.filter({hasText:row.label+' latest reported correction date'});assert.equal(await parent.count(),1);
   if(row.date)assert.equal(await parent.locator('td').nth(2).innerText(),row.date);
   const text=await parent.locator('a').getAttribute('href'), u=new URL(text,origin);
   assert.equal(u.search,'');const q=new URLSearchParams(u.hash.split('?')[1]);assert.equal(q.get('nc_axis'),row.family+':reported_correction_date');assert.equal(q.get('nc_from')??'',row.date);
  }
 }
 if(width===390||width===1440||fail){
  const next=page.waitForEvent('download');await page.getByRole('button',{name:'Download combined evidence CSV',exact:true}).click();
  const d=await next;let t='';for await(const c of await d.createReadStream())t+=c.toString();const [head,...data]=csv(t);
  const rows=data.map(r=>Object.fromEntries(head.map((k,j)=>[k,r[j]]))).filter(z=>z.evidence_section==='Reported correction evidence');assert.equal(rows.length,8);
  for(const [i,x] of expected.entries())for(const y of x.by){
   const by=rows.filter(z=>z.directory_ccn===x.ccn&&z.metric.startsWith(y.label+' '));assert.equal(by.length,2);
   const count=by.find(z=>z.metric.includes('rows with')),d=by.find(z=>z.metric.includes('latest'));
   assert.equal(count.value,fail&&i===0||!y.all?'':String(y.count));assert.equal(d.value,fail&&i===0?'':y.date);
   assert.equal(d.source_or_qualified_pack_sha256,y.sha);assert(d.association.includes('Not verified remediation'));
   assert.equal(d.evidence_state,fail&&i===0?'source_unavailable':!y.all?'no_retained_rows':y.date?'reported':'date_not_reported');
   for(const z of by){const u=new URL(z.facilitysignal_url);assert.equal(u.search,'');assert.equal(new URLSearchParams(u.hash.split('?')[1]).get('ccn'),x.ccn);}
  }
 }
 if(width===390){
  const i=expected.findIndex(x=>x.by.some(y=>y.date));assert(i>=0);
  const x=expected[i], y=x.by.find(o=>o.date);
  const row=page.locator('#portfolio-brief-nursing-'+x.state+'-'+x.ccn).getByRole('row').filter({hasText:y.label+' latest reported correction date'});
  await row.locator('a').click();const ch=page.locator('#nursing-chronology');await ch.waitFor();
  assert.equal(await ch.locator('[name=nc_from]').inputValue(),y.date);
  assert.equal(await ch.locator('[name=nc_axis]').inputValue(),y.family+':reported_correction_date');
  await page.goBack();await row.waitFor();await row.scrollIntoViewIfNeeded();
  const png=(await page.screenshot({type:'jpeg',quality:40,clip:{x:0,y:0,width,height:530}})).toString('base64');for(let i=0;i<png.length;i+=1400)console.log('PX '+png.slice(i,i+1400)+' END');
 }
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);
 widths.push(width);await ctx.close();
}
console.log('VERIFIED '+JSON.stringify({widths,expected,failed:expected[0].path}));
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
