
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="aaac71df3ad8b1dd91c8e62415edf31f2fc7c822", pins={"product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d","product/index.html":"08605d130fde57fef309797a5d7806421e5cd7bf","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"f6bfa201d489abbc5252fef2433f7c51fb0e3c4e"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cached=new Map(), file=(u)=>{if(!cached.has(u))cached.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cached.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}


const fs=require('node:fs'),EXPECTED_SHA="5e90bc9755111f222f0920fc4f365e20daa0f475d10e9403a9c03c0aa0162457";
const root='web/cms-nursing-regulatory/';
const date=x=>typeof x==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(x)&&!Number.isNaN(Date.parse(x))&&new Date(x).toISOString().slice(0,10)===x;
const bucket=(state,ccn)=>state+'-'+([...ccn].reduce((sum,x)=>sum+x.charCodeAt(0),0)%8);
function csvLiteral(v){if(v==null)return '';const s=String(v);return (typeof v==='number'&&v<0)?s:/^[\s]*[=+@-]/.test(s)?"'"+s:s}
(async()=>{
const packF=await file(live+'web/nursing-chain-evidence.json'),mF=await file(live+root+'manifest.json');assert.equal(packF.status,200);assert.equal(mF.status,200);
const pack=JSON.parse(packF.body), mf=JSON.parse(mF.body),state='AZ',man=sha(mF.body);
const target=pack.members.find(([ccn,st,id])=>ccn==='035070'&&st===state&&id!==null)||pack.members.find(([ccn,st,id])=>ccn==='035083'&&st===state&&id!==null);
assert(target,'both candidate Arizona examples missing group affiliation');
const id=String(target[2]),fields={};const members=pack.members.filter(([_,st,g])=>st===state&&String(g)===id);assert(members.length>=1&&members.length<=70);
const recs=new Map();for(const [ccn,st] of members){const bk=bucket(st,ccn);const f=await file(live+root+'shards/'+bk+'.json');assert.equal(f.status,200);assert.equal(sha(f.body),mf.shards[bk].sha256);const row=JSON.parse(f.body).records[ccn];assert(row);recs.set(ccn,row);}
const targetRecord=recs.get(target[0]), find=(fam,key)=>{fields[fam]=mf.sources[fam].fields;return fields[fam].indexOf(key)};
const dates=targetRecord.health_citations.map(row=>row[find('health_citations','survey_date')]).filter(date);
assert(dates.length);const chosen=dates[dates.length-1];
const cases=[
 {family:'health_citations',field:'survey_date',min:chosen,max:chosen,mode:'',link:'exact_retained_finding'},
 {family:'health_citations',field:'reported_correction_date',min:'',max:'',mode:'undated',link:'exact_retained_finding'},
 {family:'survey_dates',field:'survey_date',min:chosen,max:chosen,mode:'',link:'provider_date_context'}
];
for(const s of cases){const i=find(s.family,s.field); assert(i>=0);s.expected=new Map();for(const [ccn,record] of recs){const seen=new Map();record[s.family].forEach((row,j)=>{
 const d=date(row[i])?row[i]:'undated',n=seen.get(d)||0;seen.set(d,n+1);
 if(s.mode?d==='undated':d!=='undated'&&d>=s.min&&d<=s.max)s.expected.set(ccn+':'+(j+1),{row,p:Math.floor(n/25)+1,d});
})}assert(s.expected.size>0,s.family+':'+s.field+' empty fixture');}
const v={};for(const [p,hash] of Object.entries(pins)){const f=await file(raw+p);assert.equal(f.status,200,p);assert.equal(git(f.body),hash,p);v[p]=sha(f.body)}
assert.equal(v['product/product.js'],EXPECTED_SHA);const detached=await file(raw+'product/index.html');assert(detached.body.toString().includes('product.js?v='+EXPECTED_SHA.slice(0,16)));
const b=await chromium.launch({...(process.env.BROWSER_EXECUTABLE?{executablePath:process.env.BROWSER_EXECUTABLE}:{}),chromiumSandbox:true});
try{const results=[];
for(const width of [390,768,1024,1440,1920,2560,3440]){
 const ctx=await b.newContext({viewport:{width,height:930},acceptDownloads:true});
 try{
 const pg=await ctx.newPage(),errors=[],failed=[];pg.on('pageerror',e=>errors.push(String(e)));let block='';
 await ctx.route('**/*',async route=>{const u=new URL(route.request().url());const p=u.pathname.replace(/^\/FacilitySignal\//,'').replace(/^product\/$/,'product/index.html');
  if(u.origin!=='http://localhost:8120'||!u.pathname.startsWith('/FacilitySignal/')||(!pins[p]&&!p.startsWith('web/'))){await route.abort();return}
  try{if(block===p){await route.fulfill({status:503,body:'test unavailable',contentType:'text/plain'});return}
   const f=await file((pins[p]?raw:live)+p);if(f.status!==200)failed.push([p,f.status]);
   await route.fulfill({status:f.status,body:f.body,contentType:p.endsWith('.js')?'application/javascript':p.endsWith('.css')?'text/css':p.endsWith('.json')?'application/json':'text/html'});
  }catch(e){failed.push([p,String(e)]);await route.abort()}
 });
 const targetFor=s=>'#organizations?'+new URLSearchParams({id,state,regulatory:'1',orgdates:'1',od_axis:s.family+':'+s.field,...(s.mode?{od_mode:s.mode}:{od_from:s.min,od_to:s.max})});
 const section=pg.locator('#organization-regulatory-report[data-ready=true]');
 const button=pg.getByRole('button',{name:'Export matching source rows (CSV)',exact:true});
 const navigate=async s=>{const hash=targetFor(s);await pg.goto(base+'product/?utm_source=organization-review'+hash);try{await section.waitFor({timeout:22500});await button.waitFor({timeout:12000});}catch(e){throw Error((await pg.locator('main').innerText()).slice(0,2100)+' failures '+JSON.stringify(failed)+' '+e)}return hash};
 const each=[];
 for(const s of cases){
  const hash=await navigate(s), d=pg.waitForEvent('download',{timeout:12000});await button.click();
  const data=parse(fs.readFileSync(await (await d).path(),'utf8')), hdr=data.shift();const at=k=>{const a=hdr.indexOf(k);assert(a>=0,k);return a};
  assert.equal(data.length,s.expected.size);assert.deepEqual(hdr.slice(-fields[s.family].length),fields[s.family]);const seen=new Set();
  for(const row of data){const k=row[at('directory_ccn')]+':'+row[at('retained_pack_position')], e=s.expected.get(k);assert(e&&!seen.has(k),k);seen.add(k);
   assert.equal(row[at('directory_state')],state);assert.equal(row[at('cms_chain_id')],id);assert.equal(row[at('reported_jurisdiction_scope')],state);
   assert.equal(row[at('source_sha256')],mf.sources[s.family].source_sha256);assert.equal(row[at('pack_manifest_sha256')],man);
   assert.equal(row[at('date_qualification')],s.mode?'missing_or_uninterpreted':'calendar_date');assert.equal(row[at('retained_date_literal')],csvLiteral(e.row[fields[s.family].indexOf(s.field)]));
   assert.equal(row[at('evidence_link_scope')],s.link);assert.deepEqual(row.slice(-e.row.length),e.row.map(csvLiteral));
   const u=new URL(row[at('provider_evidence_url')]);assert.equal(u.search,'');assert.equal(u.pathname,'/FacilitySignal/product/');const q=new URLSearchParams(u.hash.split('?')[1]);
   assert.equal(q.get('ccn'),row[at('directory_ccn')]);assert.equal(q.get('state'),state);
   const ret=new URLSearchParams(q.get('return').split('?')[1]);assert.equal(ret.get('id'),id);assert.equal(ret.get('od_axis'),s.family+':'+s.field);
   if(s.link==='exact_retained_finding'){assert(u.hash.startsWith('#nursing-finding?'));assert.equal(q.get('position'),row[at('retained_pack_position')]);assert.equal(q.get('date_page'),String(e.p));assert.equal(q.get('date_ref'),e.d);}
   else{assert(u.hash.startsWith('#facility?'));assert.equal(q.get('nursing_context_axis'),s.family+':'+s.field);assert.equal(q.get('nursing_context_page'),String(e.p));assert.equal(q.get('nursing_context_date'),e.d);}
  }
  const first=data[0],u=new URL(first[at('provider_evidence_url')]);
  await pg.goto(base+'product/?utm_source=organization-review'+u.hash);
  if(s.link==='exact_retained_finding'){await pg.locator('#nursing-finding-record').waitFor({timeout:22000});assert((await pg.locator('#nursing-finding-record').innerText()).includes(first[at('tag')]));}
  else {await pg.locator('#nursing-date-context').waitFor({timeout:22000});assert((await pg.locator('#nursing-date-context').innerText()).includes(first[at('retained_date_literal')]));}
  await pg.goBack();await pg.waitForURL(url=>url.hash===hash);await section.waitFor({timeout:22000});await button.waitFor({timeout:12000});
  if((width===390||width===1440)&&s===cases[0]){
   // Recover a matching source link whose organization return lands on page two.
   const late=data.find(row=>new URLSearchParams(new URLSearchParams(new URL(row[at('provider_evidence_url')]).hash.split('?')[1]).get('return').split('?')[1]).get('od_page')==='2');
   const target=late||first;const exact=new URL(target[at('provider_evidence_url')]);
   await pg.goto(base+'product/'+exact.hash);
   await pg.locator('#nursing-finding-record').waitFor({timeout:22000});
   await pg.getByRole('link',{name:'Back to facility date context',exact:true}).click();
   await pg.locator('#nursing-date-context').waitFor({timeout:22000});
   await pg.getByRole('link',{name:'Back to research',exact:true}).click();
   const original=new URLSearchParams(exact.hash.split('?')[1]).get('return');
   await pg.waitForURL(url=>url.hash===original);await section.waitFor({timeout:22000});
   const p2=new URLSearchParams(hash.split('?')[1]);p2.set('od_page','2');
   await pg.goto(base+'product/?utm_medium=verification#organizations?'+p2);
   await section.waitFor({timeout:22000});await pg.getByText('Member chronology page 2 of 2',{exact:true}).waitFor({timeout:22000});
   const pd=pg.waitForEvent('download',{timeout:12000});await button.click();
   assert.deepEqual(parse(fs.readFileSync(await (await pd).path(),'utf8')),[hdr,...data]);
   const fiscal='#fiscal-evidence?'+new URLSearchParams({"source":"nursing","edition":"fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f.f3d7547a84713553d25f863c07eb4e00ac8561d8e84a69b83c1762794ca4ffc7","reports":"AZ:035070:1421179|AZ:035083:1421187"});
   const recovery=pg.url();
   await pg.evaluate(hash=>{location.hash=hash},fiscal);await pg.waitForURL(url=>url.hash===fiscal);
   await pg.locator('#public-fiscal-regulatory[data-ready=true]').waitFor({timeout:22000});
   assert.equal(await pg.locator('#public-fiscal-exact-reports tbody tr').count(),2);
   await pg.goBack();await pg.waitForURL(recovery);
   await pg.locator('#organization-regulatory-dates').getByText('Member chronology page 2 of 2',{exact:true}).waitFor({timeout:22000});await button.waitFor();
   await pg.goForward();await pg.waitForURL(url=>url.hash===fiscal);
   await pg.locator('#public-fiscal-regulatory[data-ready=true]').waitFor({timeout:22000});
  }
  each.push([s.family,s.field,s.mode,data.length]);
 }
 if(width===390||width===1440){
  const zero={family:'health_citations',field:'survey_date',min:'1900-01-01',max:'1900-01-01',mode:''};
  await navigate(zero);assert(await button.isDisabled());
  block=root+'shards/'+bucket(state,target[0])+'.json';await pg.reload();
  await pg.locator('#organization-regulatory-report[data-ready=error]').waitFor({timeout:20000});assert.equal(await button.count(),0);
 }
 assert.deepEqual(errors,[]);assert.deepEqual(failed,[]);
 results.push({width,each,negative:width===390||width===1440});
 }finally{await ctx.close()}
}
console.log(JSON.stringify({status:'pass',candidate:ref,id,state,member_count:members.length,asset_sha:v,window:chosen,results},null,2));
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
