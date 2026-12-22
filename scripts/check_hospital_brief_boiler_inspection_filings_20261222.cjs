const BASE="d04f03da7846865313f9c1afa01f9c5b7c0ae14c",pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"6d3dd34de7c890602d1207d275186bd7345ef316","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"d3ff83050314c01d939453d64458a31734bc83d4"};
function transform(src){
 const k="function hospitalPropertyRows(r,d,sites){";
 const l='if(family==="FS-190")result.push(...hospitalBuildingBenchmarkRows(d,site,cityBack,base));';
 const m='if(section==="NYC reported building benchmarks")app.append(node("p","small",propertyRows.find(row=>row.section===section).association));';
 const n='x.section==="NYC reported building benchmarks"?location.origin';
 if([k,l,m,n].some(x=>src.split(x).length!==2))throw Error("Unexpected candidate baseline");
 return src.replace(k,`function hospitalBoilerInspectionRows(d,site,cityBack,base){
 const family="FS-191",section="NYC reported boiler inspections",records=site.records[family].map(x=>waterValues(x,d.columns[family])),src=d.sources[family];
 const resolve=waterExactRecordResolver(d,site,{family,back:cityBack},family);
 const association=buildingScopes[family]+" Exact city building and lot only; hospital association is street and ZIP only. Counts are retained filings, not boilers. A filing marked Accepted is not clearance.";
 const prefix=site.bin_bbl+" · ", group={...base,section,association,source:family+" · "+src.dataset,period:src.rows_updated_utc,
  href:waterRoute({site:site.row,family,back:cityBack}),reference:null,unit:"source rows"};
 const exactDate=v=>{
  const m=/^([0-9]{2})\\/([0-9]{2})\\/([0-9]{4})(?:[ T].*)?$/.exec(String(v??""));
  if(!m)return "";
  const date=m[3]+"-"+m[1]+"-"+m[2],t=new Date(date+"T00:00:00Z");
  return Number.isFinite(t.getTime())&&t.toISOString().slice(0,10)===date?date:""
 };
 const count=(metric,value,extra={})=>({...group,metric:prefix+metric,value,state:value===0?"reported_zero":"reported",...extra});
 const dated=records.map(r=>({r,date:exactDate(r.inspection_date)})),latest=dated.map(x=>x.date).sort().at(-1);
 const result=[count("Historical filings reporting defects",records.filter(r=>r.defects_exist==="Yes").length),
  count("Historical filings with no usable defect flag",records.filter(r=>r.defects_exist!=="Yes"&&r.defects_exist!=="No").length),
  count("Historical filings with no usable inspection date",dated.filter(x=>!x.date).length)];
 if(!latest)return result;
 const groupLatest=dated.filter(x=>x.date===latest);
 result.push(count("Filings on the latest reported inspection date",groupLatest.length,{period:latest}),
  count("Filings reporting defects on the latest reported date",groupLatest.filter(({r})=>r.defects_exist==="Yes").length,{period:latest}));
 for(const {r} of groupLatest){
  const href=resolve(r.row);
  if(!href)continue;
  const usable=r.defects_exist==="Yes"||r.defects_exist==="No";
  result.push({...group,metric:prefix+"Defects reported on filing "+r.row,value:usable?r.defects_exist:null,state:usable?"reported":"not_reported",
   unit:"reported defect flag",period:latest,reference:r.row,href});
 }
 return result
}
`+k).replace(l,l+'\n   if(family==="FS-191"&&checked)result.push(...hospitalBoilerInspectionRows(d,site,cityBack,base));')
 .replace(m,m.replace('section==="NYC reported building benchmarks"','["NYC reported building benchmarks","NYC reported boiler inspections"].includes(section)'))
 .replace(n,'["NYC reported building benchmarks","NYC reported boiler inspections"].includes(x.section)?location.origin');
}
const {chromium}=require(process.env.PLAYWRIGHT_MODULE);
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const live='https://jeremyhennessy.github.io/FacilitySignal/',raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+BASE+'/',origin='http://localhost:8131/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'),git=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const mem=new Map();function get(u){if(!mem.has(u))mem.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(25000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return mem.get(u);}
const prop='#hospital-brief?source=hospital&state=NY&ccn=330019';
const js='product/product.js',html='product/index.html';
const publicPath=h=>origin+'product/?utm_source=release_candidate'+h;
const ready=(p,s)=>p.locator('#content[data-ready="'+s+'"]').waitFor({timeout:45000});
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
 return {c,p,errors};
 }



 const sec=p=>p.locator('#hospital-brief-nyc-reported-boiler-inspections');
 const baselineBoiler=p=>p.locator('#hospital-brief-nyc-address-candidates').getByRole('row').filter({hasText:'3182231/3067720004 · Boiler inspection filings (rows)'});
 const open=async p=>{await p.goto(publicPath(prop));await baselineBoiler(p).waitFor({timeout:45000});};
 const named=(p,name)=>sec(p).getByRole('row').filter({hasText:name});
 try{
  const base=await session(390,false);
  try{await open(base.p);assert.equal(await sec(base.p).count(),0);}finally{await base.c.close()}
  const pack=await get(live+'web/nyc-property-refresh/evidence.json');
  assert.equal(sha(pack.body),'02a8d34a68d6fda12e92fd944c34364440a45d00046897bb6b7f402742427c5b');
  const d=JSON.parse(pack.body),rows=d.properties['3182231/3067720004']['FS-191'],nYes=rows.filter(r=>r[5]==='Yes').length;
  const latest=rows.filter(r=>r[4]==='10/08/2026 00:00:00');
  assert.equal(rows.length,31);assert.equal(nYes,2);assert.equal(latest.length,3);
  for(const width of [360,390,768,1024,1440,1920,2560,3440]){
   const {c,p,errors}=await session(width,true);
   try{
    await open(p);await sec(p).waitFor();
    assert.equal(await named(p,'Historical filings reporting defects').getByRole('cell').nth(1).innerText(),'2');
    const recent=named(p,'Filings reporting defects on the latest reported date');
    assert.equal(await recent.getByRole('cell').nth(1).innerText(),'0');
    assert.equal(await recent.getByRole('cell').nth(3).innerText(),'2026-10-08');
    assert(await p.getByText('A filing marked Accepted is not clearance.',{exact:false}).first().isVisible());
    for(const row of latest){
     const line=named(p,'Defects reported on filing '+row[0]);
     assert.equal(await line.getByRole('cell').nth(1).innerText(),row[5]);
     const url=new URLSearchParams((await line.locator('a').getAttribute('href')).split('?')[1]);
     assert.equal(url.get('record'),row[0]);assert.equal(url.get('family'),'FS-191');
    }
    if(width===390||width===1440){
     const dl=p.waitForEvent('download');
     await p.getByRole('button',{name:'Download hospital evidence brief CSV',exact:true}).click();
     let csv='';for await(const ch of await (await dl).createReadStream())csv+=ch.toString();
     const selected=csv.split(/\r?\n/).filter(x=>x.includes('NYC reported boiler inspections'));
     assert.equal(selected.length,8);assert(!selected.some(x=>x.includes('utm_source')));
     assert(selected.some(x=>x.includes('row-4y9f_i4zs.te66')&&x.includes('2026-10-08')));
     await named(p,'Defects reported on filing '+latest[0][0]).locator('a').click();
     const exact=p.locator('#water-exact-record');await exact.waitFor();assert(p.url().includes(latest[0][0]));
     const ret=p.getByRole('link',{name:'Back to hospital evidence brief',exact:true});
     await p.reload();await exact.waitFor();assert.equal(await ret.getAttribute('href'),prop);
     await ret.click();await sec(p).waitFor();await p.goBack();await exact.waitFor();await p.goForward();await sec(p).waitFor();
    }
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);
    console.log('WIDTH '+width)
   }finally{await c.close()}
  }
  console.log('VERIFIED 31 public filings; historical 2 flagged; latest 3 filings, 0 defect flags; exact links and clean CSV');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
