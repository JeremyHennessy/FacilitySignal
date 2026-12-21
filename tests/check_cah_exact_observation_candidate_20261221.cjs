
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="fdb700c207910ef764a02f963cc05a0e4905f3d5",pins={"product/client.css":"c97ed5667c5fea79f106af4e340b4993eef1b10b","product/index.html":"e4688ffb910c2c27fc0f81ae7728f37e2f0a8e35","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"5e6a1608fc13900e5437f121704827a92808d668"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const cache=new Map(), file=u=>{if(!cache.has(u))cache.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cache.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}
async function get(path,hash){const a=await file(live+path);assert.equal(a.status,200,path);assert.equal(sha(a.body),hash,path);return JSON.parse(a.body)}
if(process.argv.includes('--census')){

const {createHash}=require('node:crypto'),assert=require('node:assert/strict'),base='https://jeremyhennessy.github.io/FacilitySignal/web/cms-qcor-cah/';
const get=async(p,hash)=>{const r=await fetch(base+p,{signal:AbortSignal.timeout(16000)});assert.equal(r.status,200,p);const b=Buffer.from(await r.arrayBuffer());assert.equal(createHash('sha256').update(b).digest('hex'),hash,p);return JSON.parse(b)};
(async()=>{const m=await get('manifest.json','ee1bbc91c01ead95af58838a1d6c4733fdbd0aff5e91e5662441618cd8a3dd38'),states=Object.keys(m.shards),ord=new Set(),missing={},totals={states:states.length,rows:0,memos:0,tagged:0,unlinked:0};
for(let i=0;i<states.length;i+=6)for(const s of await Promise.all(states.slice(i,i+6).map(x=>get('shards/'+x+'.json',m.shards[x].sha256)))){assert.equal(s.rows.length,m.shards[s.state].rows);for(const r of s.rows){assert(!ord.has(r[0]));ord.add(r[0]);totals.rows++;if(r[11]==='memo')totals.memos++;else totals.tagged++;if(!/^[A-Z]{2}$/.test(r[4])||!/^[A-Z0-9]{6}$/.test(r[1])||!/^[A-Z0-9]{6}$/.test(r[2])||r[3]<'2010-01-04'||r[3]>'2026-09-10'||r[5]!=='qualified_postal_code'){totals.unlinked++;missing[s.state]=(missing[s.state]||0)+1;}}}
assert.equal(totals.rows,56226);console.log(JSON.stringify({totals,missing,source:m.source.source_sha256}));})().catch(e=>{console.error(e);process.exitCode=1});

}else{

(async()=>{
 const liveAssets={};for(const [p,v] of Object.entries(pins)){const a=await file(raw+p),l=await file(live+p);assert.equal(a.status,200,p);assert.equal(l.status,200,p);assert.equal(git(a.body),v,p);liveAssets[p]=git(l.body);if(p.endsWith('.js'))new(require('node:vm').Script)(a.body.toString())}
 const ht=(await file(raw+'product/index.html')).body.toString();for(const n of ['product.js','product.css','client.css'])assert(ht.includes(n+'?v='+sha((await file(raw+'product/'+n)).body).slice(0,16)));
 const manifest='web/cms-qcor-cah/manifest.json', m=await get(manifest,'ee1bbc91c01ead95af58838a1d6c4733fdbd0aff5e91e5662441618cd8a3dd38'), state='TX',path='web/cms-qcor-cah/shards/'+state+'.json', shard=await get(path,m.shards[state].sha256);
 const group=(a,b)=>a[1]===b[1]&&a[2]===b[2]&&a[3]===b[3]&&a[4]===b[4];
 const row=shard.rows.find(r=>r[12]==='one_exact_ccn_state_candidate'&&r[11]==='nonmemo_tag'&&r[2].length===6&&shard.rows.filter(s=>group(r,s)&&s[0]!==r[0]).length>=3);
 assert(row); const rows=shard.rows.filter(r=>group(r,row)).sort((a,b)=>a[0]-b[0]), unrelated=shard.rows.find(r=>!group(r,row));
 const data={state,ccn:row[1],event:row[2],date:row[3],edition:m.source.source_sha256};
 const url=(extra={},utm='')=>base+'product/'+utm+'#cah-regulatory?'+new URLSearchParams({...data,...extra});
 const browser=await chromium.launch({headless:true,chromiumSandbox:true,executablePath:process.env.BROWSER_EXECUTABLE});
 const result={runtime:ref,liveAssets,state,id:row[1],group:row[2],surveyDate:row[3],ordinal:row[0],groupRows:rows.length,source:m.source.source_sha256,widths:[],controls:[]};
 async function start(w,fail=false){const c=await browser.newContext({viewport:{width:w,height:900},acceptDownloads:true,serviceWorkers:'block'}),errors=[],requests=[];
  await c.route('**/*',async r=>{try{const t=new URL(r.request().url()),p=t.pathname.replace('/FacilitySignal/','').replace(/^product\/$/,'product/index.html');if(t.origin!=='http://localhost:8120')return await r.abort();
    requests.push(p);if(fail&&p===path)return r.fulfill({status:503,body:'temporary source outage'});
    const a=Object.hasOwn(pins,p)?await file(raw+p):p.startsWith('web/')?await file(live+p+t.search):{status:404,body:Buffer.from('')};
    await r.fulfill({status:a.status,body:a.body,contentType:p.endsWith('.html')?'text/html':p.endsWith('.js')?'text/javascript':p.endsWith('.css')?'text/css':'application/json'});
  }catch(e){errors.push(e.message);await r.abort().catch(()=>{})}});const p=await c.newPage();p.setDefaultTimeout(28000);p.on('pageerror',e=>errors.push(e.message));return {c,p,errors,requests}}
 async function download(p,btn){const evt=p.waitForEvent('download');await btn.click();const d=await evt, stream=await d.createReadStream(),buf=[];for await(const v of stream)buf.push(v);
  return parse(Buffer.concat(buf).toString('utf8').replace(/^\uFEFF/,''))}
 const root=p=>p.locator('#cah-history'),one=p=>p.locator('#cah-exact-observation');
 const hdr=['source_id','source_sha256','source_capture','prior_reduced_source_sha256',...m.source.fields,'Exact FacilitySignal evidence URL'];
 const asCSV=(r)=>[m.source.source_id,m.source.source_sha256,m.source.source_capture,m.source.prior_reduced_source_sha256,...r.map(x=>x===null?'':String(x)),url({row:r[0]})];
 try{
 for(const w of [390,768,1024,1440,1920,2560,3440]){const {c,p,errors,requests}=await start(w);
 try{
 await p.goto(url({},'?utm_source=qa'));await root(p).getByRole('heading',{name:'Exact reported CAH survey',exact:true}).waitFor();
 const rec=p.getByRole('link',{name:'Inspect CAH source row '+row[0],exact:true});await rec.focus();await p.keyboard.press('Enter');
 await one(p).getByRole('heading',{name:'Exact reported CAH source observation',exact:true}).waitFor();
 const values=await one(p).locator('dd').allTextContents();
 assert.deepEqual(values,row.map(x=>x===null?'Not retained':String(x)),JSON.stringify({values,row}));
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'document overflow at '+w);
 const [head,body,...rest]=await download(p,one(p).getByRole('button',{name:'Export this CAH observation',exact:true}));assert.deepEqual(head,hdr);assert.deepEqual(body,asCSV(row));assert.equal(rest.length,0);
 await p.goBack();await root(p).getByRole('heading',{name:'Exact reported CAH survey',exact:true}).waitFor();
 await p.goForward();await one(p).getByRole('heading',{name:'Exact reported CAH source observation',exact:true}).waitFor();
 await p.reload();await one(p).getByRole('heading',{name:'Exact reported CAH source observation',exact:true}).waitFor();
 await one(p).getByRole('link',{name:'Open complete reported CAH survey',exact:true}).click();await root(p).getByRole('heading',{name:'Exact reported CAH survey',exact:true}).waitFor();
 const [gh,...gg]=await download(p,p.locator('#cah-results').getByRole('button',{name:'Export matching CAH observations',exact:true}));assert.deepEqual(gh,hdr);assert.deepEqual(gg,rows.map(asCSV));
 assert(requests.includes(path));assert(!requests.some(x=>x.startsWith('web/cms-qcor-cah/shards/')&&x!==path));assert.deepEqual(errors,[]);
 result.widths.push(w);
 }finally{await c.close()}}
 for(const [label,u,fail,status,noShard] of [
  ['wrong ordinal association',url({row:unrelated[0]}),false,'invalid',false],
  ['duplicate row parameters',url({row:row[0]})+'&row='+row[0],false,'invalid',true],
  ['wrong edition',url({row:row[0],edition:'0'.repeat(64)}),false,'invalid',true],
  ['wrong reported date',url({row:row[0],date:'2011-02-02'}),false,'invalid',false],
  ['unavailable published shard',url({row:row[0]}),true,'error',false]
 ]){const {c,p,errors,requests}=await start(390,fail);try{await p.goto(u);await p.locator('#cah-history[data-ready="'+status+'"]').waitFor();assert.equal(await one(p).count(),0);assert.equal(await p.getByRole('button',{name:'Export this CAH observation'}).count(),0);if(noShard)assert(!requests.includes(path));assert.deepEqual(errors,[]);result.controls.push(label)}finally{await c.close()}}
 console.log(JSON.stringify(result));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});

}
