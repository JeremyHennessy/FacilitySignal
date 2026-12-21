const BASE="365447f136d3c84f156944cd00766378a0940609",pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"51774d63c12502f488ee2049e8d4f1c87c1d3bf7","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"d406ed3f1e17530d1a4ffd48076044dd80579511"};
function transform(src){
const k='function hospitalPropertyRows(r,d,sites){';
const l='result.push({...row,association:propertyScope,metric:pair+" · "+waterFamilies[family]+" (rows)",value:records.length});';
const n=':new URL(x.href,base).href])];';
const m='if(section==="NYC address candidates")app.append(node("p","small",propertyRows[0].association));';
if([k,l,m].some(x=>src.split(x).length!==2))throw Error('Unexpected candidate baseline');
if(src.split(n).length!==2)throw Error('Unexpected CSV baseline');
return src.replace(n,':new URL(x.href,x.section==="NYC reported building benchmarks"?location.origin+location.pathname:base).href])];').replace(k,`function hospitalBuildingBenchmarkRows(d,site,cityBack,base){
 const family="FS-190",columns=d.columns[family],src=d.sources[family],fields=[
  ["property_gfa_self_reported","sq ft"],["site_eui_kbtu_ft","kBtu/sq ft"],["water_use_all_water_sources","kgal"],
  ["direct_ghg_emissions_metric","metric tons CO2e"],["net_emissions_metric_tons","metric tons CO2e"]];
 const exactHref=waterExactRecordResolver(d,site,{family,back:cityBack},family),result=[];
 const association=benchmarkLimits+" Hospital association is street and ZIP only. Floor area and meter coverage may differ across filings. Do not infer efficiency, occupancy or compliance.";
 for(const raw of site.records[family]){
  const record=waterValues(raw,columns),href=exactHref(record.row),year=String(record.report_year??"");
  if(!href||!/^[0-9]{4}$/.test(year))continue;
  for(const [field,unit] of fields){
   if(!columns.includes(field))continue;
   const value=record[field],numeric=/^-?(?:[0-9]+(?:\\.[0-9]+)?|\\.[0-9]+)$/.test(String(value??""))&&Number.isFinite(Number(value));
   result.push({...base,section:"NYC reported building benchmarks",reference:record.row,href,association,
    period:year,source:family+" · "+src.dataset+" · "+src.rows_updated_utc,
    metric:site.bin_bbl+" · "+year+" · "+buildingValueLabel(d,family,field),value:numeric?value:null,unit,
    state:numeric?(Number(value)===0?"reported_zero":"reported"):"not_reported"});
  }
 }
 return result
}
`+k).replace(l,l+'\n   if(family==="FS-190")result.push(...hospitalBuildingBenchmarkRows(d,site,cityBack,base));')
.replace(m,m+'\n  if(section==="NYC reported building benchmarks")app.append(node("p","small",propertyRows.find(row=>row.section===section).association));');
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



 const sec=p=>p.locator('#hospital-brief-nyc-reported-building-benchmarks');
 const counts=p=>p.locator('#hospital-brief-nyc-address-candidates').getByRole('row').filter({hasText:'3182231/3067720004 · Energy, water and reported hospital resources (rows)'});
 const wait=async p=>{await p.goto(publicPath(prop));await counts(p).waitFor({timeout:45000});};
 const aRow=(p,y,word)=>sec(p).getByRole('row').filter({hasText:y}).filter({hasText:word});
 try {
  const old=await session(390,false);
  try{await wait(old.p);assert.equal(await sec(old.p).count(),0);}finally{await old.c.close()}
  const pack=await get(live+'web/nyc-property-refresh/evidence.json');
  assert.equal(sha(pack.body),'02a8d34a68d6fda12e92fd944c34364440a45d00046897bb6b7f402742427c5b');
  const d=JSON.parse(pack.body),col=d.columns['FS-190'],rows=d.properties['3182231/3067720004']['FS-190'];
  const map=new Map(rows.map(raw=>[raw[col.indexOf('report_year')],Object.fromEntries(col.map((x,i)=>[x,raw[i]]))]));
  assert.equal(map.size,2);
  for(const width of [360,390,768,1024,1440,1920,2560,3440]){
   const {c,p,errors}=await session(width,true);
   try{
    await wait(p);await sec(p).waitFor();assert.equal(await sec(p).getByRole('row').count(),11);
    for(const [year,row] of map){
     for(const [field,name] of [['water_use_all_water_sources','Water Use (All Water Sources)'],['site_eui_kbtu_ft','Site EUI'],['property_gfa_self_reported','Property GFA'],['direct_ghg_emissions_metric','Direct GHG'],['net_emissions_metric_tons','Net Emissions']]){
      const ui=aRow(p,year,name);assert.equal(await ui.count(),1);
      const v=ui.getByRole('cell').nth(1);
      assert.equal(await v.innerText(),row[field]??'Not reported');
      const l=await ui.getByRole('link').getAttribute('href'), query=new URLSearchParams(l.split('?')[1]);
      assert.equal(query.get('record'),row.row);assert.equal(query.get('family'),'FS-190');assert(query.get('pack'));
     }
    }
    assert(await p.getByText('Floor area and meter coverage may differ across filings.',{exact:false}).first().isVisible());
    if(width===390||width===1440){
     const download=p.waitForEvent('download');await p.getByRole('button',{name:'Download hospital evidence brief CSV',exact:true}).click();
     let csv='';for await(const chunk of await (await download).createReadStream())csv+=chunk.toString();
     const selected=csv.split(/\r?\n/).filter(x=>x.includes('NYC reported building benchmarks'));assert.equal(selected.length,10);
     assert(selected.some(x=>x.includes('8194.3')&&x.includes('row-m8hq~evjy.wgg9')&&x.includes('source%3Dhospital')));assert(!selected.some(x=>x.includes('utm_source')));
     await aRow(p,'2025','Site EUI').getByRole('link').click();
     const exact=p.locator('#water-exact-record');await exact.waitFor();assert(p.url().includes('row-4cvz'));
     await p.reload();await exact.waitFor();
     const ret=p.getByRole('link',{name:'Back to hospital evidence brief',exact:true});
     assert.equal(await ret.getAttribute('href'),prop);await ret.click();await sec(p).waitFor();
     await p.goBack();await exact.waitFor();await p.goForward();await sec(p).waitFor();
    }
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);
    console.log('WIDTH '+width);
   }finally{await c.close()}
  }
  console.log('VERIFIED 10 exact retained building findings; missing kept blank; no inference from footprint changes');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
