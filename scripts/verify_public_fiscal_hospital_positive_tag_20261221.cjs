
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="7b7faad47c4867b26c99e2befa88bc0b4e1ec663", pins={"product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d","product/index.html":"670ec19356bdd0f7ebdb8c6b6e3a7ff1e9b2dde4","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"48b4645122910fe085a8b6dbd026318b59bfd14a"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const em='web/cms-qcor-emtala/', manifestSha='3f031da1b74a89b68b8c234f8833fe80f9010e4ed21cc60d96f2288778757713';
const cached=new Map(), file=(u)=>{if(!cached.has(u))cached.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cached.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}

const cases=[{"source":"hospital","edition":"48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5.b4aa66f4d1d3022a2edef36ef2c971ca6b5f042f04166fd405e9b59f3faf11d4.6a4aacb73dfd4fb9e1e4c7036869fc4e56b7981206c2ab7bafc38a98993a1b36","rows":["AZ:030030:817892","AZ:030094:817798"],"report":"817892","sourceSelector":"#hospital-finding-record","finding":"hospital-finding","latest":"7343","latestLabel":"Memo row 7343","counts":[["1","0","1","0"],["0","0","0","0"]],"start":"2024-04-01","end":"2025-03-31"},{"source":"nursing","edition":"fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f.f3d7547a84713553d25f863c07eb4e00ac8561d8e84a69b83c1762794ca4ffc7","rows":["AZ:035070:1421179","AZ:035083:1421187"],"report":"1421179","finding":"nursing-finding","latest":"6","latestLabel":"Health F0600","counts":[["8","4"],null],"start":"2024-01-01","end":"2024-12-31"}];



(async()=>{
 const hosp=cases[0],mf=await file(live+"web/cms-qcor-hospital/manifest.json");assert.equal(mf.status,200);const q=JSON.parse(mf.body),m=sha(mf.body);
 const f0=await file(live+"web/hcris-capacity/hospital.json");assert.equal(f0.status,200);assert.equal(sha(f0.body),hosp.edition.split('.')[0]);
 const p=JSON.parse(f0.body).records.filter(x=>x.state==='AZ'), records=new Map();
 for(const n of [...new Set(p.map(x=>x.state+'-'+([...x.ccn].reduce((i,c)=>i+c.charCodeAt(0),0)%8)))]){
  const f=await file(live+'web/cms-qcor-hospital/shards/'+n+'.json');assert.equal(f.status,200);assert.equal(sha(f.body),q.shards[n].sha256);
  for(const [k,v] of Object.entries(JSON.parse(f.body).records))if(v.directory_sources?.join(',')==='hospital')records.set(k,v.rows);
 }
 const groupOf=r=>(records.get(r.ccn)||[]).filter(x=>x[2]>=r.period_begin&&x[2]<=r.period_end&&x[7]==='tag'&&x[4]).sort((a,b)=>b[2].localeCompare(a[2])||a[0]-b[0]);
 const pair=p.flatMap(x=>{
  const a=groupOf(x);if(!a.length)return [];
  return p.filter(y=>x.ccn!==y.ccn&&x.period_begin===y.period_begin&&x.period_end===y.period_end).flatMap(y=>{
   const b=groupOf(y);if(!b.length)return [];
   const same=a.find(z=>b.some(w=>w[4]===z[4]));return [{x,y,a,b,tag:(same||a[0])[4],overlap:!!same}];
  });
 }).sort((a,b)=>Number(b.overlap)-Number(a.overlap))[0];
 assert(pair,'AZ same-date hospital pair with tagged original rows');
 const scope=[pair.x,pair.y], hash='#fiscal-evidence?'+new URLSearchParams({source:'hospital',edition:hosp.edition,reports:scope.map(x=>x.state+':'+x.ccn+':'+x.report_key).join('|')});
 for(const [n,h] of Object.entries(pins)){const o=await file(raw+n);assert.equal(git(o.body),h,n)}
 const b=await chromium.launch({...(process.env.BROWSER_EXECUTABLE ? {executablePath:process.env.BROWSER_EXECUTABLE} : {}),chromiumSandbox:true});
 try{
 for(const width of [390,1440]){
 const cx=await b.newContext({viewport:{width,height:900},acceptDownloads:true});
 try{
 await cx.route('**/*',async route=>{const u=new URL(route.request().url()),n=u.pathname.replace(/^\/FacilitySignal\//,'').replace(/^product\/$/,'product/index.html');
  if(u.origin!=='http://localhost:8120'||!u.pathname.startsWith('/FacilitySignal/')||(!pins[n]&&!n.startsWith('web/'))){await route.abort();return}
  const f=await file((pins[n]?raw:live)+n);await route.fulfill({status:f.status,body:f.body,contentType:n.endsWith('.js')?'application/javascript':n.endsWith('.css')?'text/css':n.endsWith('.json')?'application/json':'text/html'});
 });
 const page=await cx.newPage();await page.goto(base+'product/?utm_source=hospital_tag'+hash);
 const cmp=page.locator('#public-fiscal-exact-tag-comparison');await cmp.locator('summary').press('Enter',{timeout:25000});
 await cmp.locator('select').selectOption({label:'Hospital QCOR tag · '+pair.tag});
 const rows=cmp.locator('#public-fiscal-exact-tag-rows tbody tr');assert.equal(await rows.count(),2);
 const download=page.waitForEvent('download');await cmp.getByRole('button',{name:'Download exact tag comparison CSV'}).click();
 const got=await download;const data=parse(require('node:fs').readFileSync(await got.path(),'utf8'));data.shift();
 for(let i=0;i<2;i++){
  const r=scope[i],same=[pair.a,pair.b][i].filter(z=>z[4]===pair.tag);
  assert.deepEqual(data[i].slice(0,10),['hospital_qcor',pair.tag,r.state,r.ccn,r.report_key,r.period_begin,r.period_end,'rows_in_period',String(same.length),m]);
  assert.equal((await rows.nth(i).locator('td').allTextContents())[3],String(same.length));
  if(same.length){const url=new URL(data[i][10]),[view,p]=url.hash.split('?'),v=new URLSearchParams(p);assert.equal(url.search,'');assert.equal(view,'#hospital-finding');assert.equal(v.get('ordinal'),String(same[0][0]));assert.equal(v.get('ccn'),r.ccn);assert.equal(v.get('fiscal_return'),hash);}
  else assert.equal(data[i][10],'');
 }
 console.log(JSON.stringify({hospitalPositiveTag:true,ref,width,tag:pair.tag,reports:scope.map(x=>x.ccn+':'+x.report_key),counts:data.map(x=>x[8]),sharedAcrossBoth:pair.overlap,chrome:b.version()}));
 }finally{await cx.close()}
 }
 }finally{await b.close()}
})().catch(e=>{console.error(e.stack);process.exitCode=1});
