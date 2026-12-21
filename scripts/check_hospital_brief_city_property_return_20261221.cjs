const BASE="9cb48a76271f27129e537166f787189306f65338",pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"6a88d32006059cbda587caefe66190e54ba80439","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"2fb8c63d3364fd520935c69f10e685463eb8b502"};
function transform(s){
 const a='function waterSite(d,sites,p,signal){';
 const b='const drill=panel(r.facname,link("Return to city sites",waterRoute(waterListReturn(p.back))),';
 const c='link(p.from_changes?"Return to building edition comparison":"Return to building records",back,"button secondary"),';
 const d='const matches=waterFilters(sites,{source:"hospital",ccn:r.ccn});';
 const e='reference:pair,href:waterRoute({site:site.row}),source:"FS-182';
 const f='reference:pair,href:waterRoute({site:site.row,family}),source:family';
 if([a,b,c,d,e,f].some(x=>s.split(x).length!==2))throw Error("unexpected origin baseline");
 return s.replace(a,`function hospitalBriefFromCitySite(r,back){
  const scope=waterListReturn(back);
  if(scope.source!=="hospital"||!r.address_candidates.some(([source,id,date])=>source==="hospital"&&id===scope.ccn&&date===sourcePins.hospital[1]))return null;
  return link("Back to hospital evidence brief",route("hospital-brief",{source:"hospital",state:"NY",ccn:scope.ccn}),"button secondary")
 }
 `+a).replace(b,b+'hospitalBriefFromCitySite(r,p.back),')
 .replace(c,c+'hospitalBriefFromCitySite(r,p.back),')
 .replace(d,d+'\n const cityBack=waterListBookmark({source:"hospital",ccn:r.ccn});')
 .replace(e,e.replace('site:site.row','site:site.row,back:cityBack'))
 .replace(f,f.replace('site:site.row,family','site:site.row,family,back:cityBack'));
}
const {chromium}=require(process.env.PLAYWRIGHT_MODULE);
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const live='https://jeremyhennessy.github.io/FacilitySignal/',raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+BASE+'/',origin='http://localhost:8131/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'),git=b=>createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const mem=new Map();function get(u){if(!mem.has(u))mem.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(25000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return mem.get(u);}
const nPin='36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce';
const correction='#compare?'+new URLSearchParams({providers:[['NY','335148'],['AZ','035070']].map(([s,c])=>['nursing',s,c,nPin].join(':')).join('|')});
const fiscal='#fiscal-evidence?'+new URLSearchParams({source:'hospital',edition:'48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5.b4aa66f4d1d3022a2edef36ef2c971ca6b5f042f04166fd405e9b59f3faf11d4.6a4aacb73dfd4fb9e1e4c7036869fc4e56b7981206c2ab7bafc38a98993a1b36',reports:'KY:180017:795634|FL:100093:794731|AR:040119:815267',brief_measure:'maintenance'});
const prop='#hospital-brief?source=hospital&state=NY&ccn=330019';
const js='product/product.js',html='product/index.html';
const publicPath=h=>origin+'product/?utm_source=release_candidate'+h;
const ready=(p,s)=>p.locator('#content[data-ready="'+s+'"]').waitFor({timeout:45000});
const nursingRow=p=>p.locator('#portfolio-brief-nursing-NY-335148, #portfolio-brief-NY-335148').getByRole('row').filter({hasText:'Health latest reported correction date'});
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


 const h=p=>p.locator('#hospital-brief-nyc-address-candidates');
 const report=p=>h(p).getByRole('row').filter({hasText:'3182231/3067720004 · Energy, water and reported hospital resources (rows)'});
 const ret=p=>p.getByRole('link',{name:'Back to hospital evidence brief',exact:true});
 const records=p=>p.locator('#water-property-records');
 const exact=p=>p.locator('#water-exact-record');
 const open=async p=>{await p.goto(publicPath(prop));await report(p).waitFor({timeout:45000});await report(p).locator('a').click();await records(p).waitFor({timeout:45000});};
 const site='row-anft_d2xr-p9p4';
 try{
  const base=await session(390,false);
  try{await open(base.p);assert.equal(await ret(base.p).count(),0);await base.p.getByRole('link',{name:'Return to city sites',exact:true}).waitFor();}finally{await base.c.close()}
  console.log('BASE NYC benchmark loses its return to the originating hospital brief');
  for(const width of [360,390,768,1024,1440,1920,2560,3440]){
   const {c,p,errors}=await session(width,true);
   try {
    await open(p);assert.equal(await ret(p).count(),1,await p.locator('#content').innerText().then(s=>s.slice(0,4200)));
    assert.equal(await ret(p).getAttribute('href'),prop);
    const clean=await p.getByRole('link',{name:'Return to city sites',exact:true}).getAttribute('href');
    assert.equal(new URLSearchParams(clean.split('?')[1]).get('ccn'),'330019');
    if(width===390||width===1440){
     const button=p.waitForEvent('download');await p.getByRole('button',{name:'Export links to building source rows (CSV)',exact:true}).click();
     let text='';for await(const b of await (await button).createReadStream())text+=b.toString();
     assert(text.includes(site));assert(text.includes('FS-190'));assert(!text.includes('utm_source'));assert(text.includes('330019'));
     const row=records(p).getByRole('link',{name:/Open exact source row/}).first();
     await row.click();await exact(p).waitFor();assert.equal(await ret(p).getAttribute('href'),prop);
     await p.reload();await exact(p).waitFor();assert.equal(await ret(p).getAttribute('href'),prop);
     await exact(p).getByRole('link',{name:'Return to building records',exact:true}).click();await records(p).waitFor();assert.equal(await ret(p).getAttribute('href'),prop);
     await ret(p).click();await report(p).waitFor();
     await p.goBack();await records(p).waitFor();await p.goForward();await report(p).waitFor();
     const unrelated='#commercial?'+new URLSearchParams({context:'building-water',site,family:'FS-190',back:'source=hospital&ccn=101304'});
     await p.goto(publicPath(unrelated));await records(p).waitFor();assert.equal(await ret(p).count(),0);
    }
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);
    console.log('WIDTH '+width);
   }finally{await c.close()}
  }
  console.log('VERIFIED exact hospital/property/record return, mismatch withheld, portable export preserved');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
