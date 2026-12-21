const BASE="276f3dead4deec4bf8f82219dbbc607259930d62", pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"ba950004944bc00ae7eba6e1b32869ae31357f1d","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"b21c665a039d77eb5ae6a90356865c09ffe3b69f"};
function transform(s){
const a='function nursingBriefRows(r,reg,affiliation,reports,cycle,financial,includePrivateFinancial=true){';
const b='const opts={regulatory_source:family,regulatory_focus:1,nursing_chronology:1,nc_axis:nursingDateAxisKey(axis),return:nursingBriefHref(r,"facility-brief")};';
const c='nursingBriefRows(r,reg,affiliation,reports,cycle,financial?.value,!shared||snfPublic()),...nursingExpenseBriefRows';
if([a,b,c].some(x=>s.split(x).length!==2))throw Error("unexpected correction baseline");
return s.replace(a,a.replace('true){','true,correctionReturn=""){')).replace(b,b.replace('return:nursingBriefHref(r,"facility-brief")','return:correctionReturn||nursingBriefHref(r,"facility-brief")')).replace(c,c.replace('!shared||snfPublic())','!shared||snfPublic(),href.length<1000?href:"")'));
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
const nursingRow=p=>p.locator('#portfolio-brief-nursing-NY-335148').getByRole('row').filter({hasText:'Health latest reported correction date'});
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
 try{
 {
  const {c,p,errors}=await session(390,false);await p.goto(publicPath(correction));await nursingRow(p).locator('a').click();
  const back=p.getByRole('link',{name:'Back to research',exact:true});assert.match(await back.getAttribute('href'),/^#facility-brief\?/);
  assert.deepEqual(errors,[]);await c.close();
 }
 for(const width of [360,390,768,1024,1440,1920,2560,3440]){
  const {c,p,errors}=await session(width,true);
  try{
   await p.goto(publicPath(correction));const row=nursingRow(p);await row.waitFor({timeout:45000});
   const target=await row.locator('a').getAttribute('href'), params=new URLSearchParams(target.split('?')[1]);assert.equal(params.get('return'),correction);
   if(width===390||width===1440){
    await row.locator('a').click();
    const dates=p.locator('#nursing-chronology');await dates.waitFor();assert.equal(await dates.locator('[name=nc_from]').inputValue(),'2026-04-22');
    const back=p.getByRole('link',{name:'Back to research',exact:true});assert.equal(await back.getAttribute('href'),correction);
    await back.click();await row.waitFor();
    await p.reload();await row.waitFor();assert.equal((new URL(p.url())).hash,correction);
    await p.goBack();await dates.waitFor();await p.goForward();await row.waitFor();
    const next=p.waitForEvent('download');await p.getByRole('button',{name:'Download combined evidence CSV',exact:true}).click();
    let csv='';for await(const c of await (await next).createReadStream())csv+=c.toString();
    assert(csv.includes('Reported correction evidence'));
    assert(csv.includes('2026-04-22'));const csvLines=csv.split('\n').filter(x=>x.includes('Reported correction evidence'));assert.equal(csvLines.length,8);
    for(const line of csvLines){assert(!line.includes('utm_source'));assert(line.includes('return=%23compare'))}
   }
   // Carry the same context through the two neighboring branch additions.
   await p.goto(publicPath(fiscal));const cost=p.locator('#public-hospital-maintenance-capacity');await cost.waitFor({timeout:45000});
   assert.deepEqual(await cost.locator('tbody tr').evaluateAll(a=>a.map(x=>x.cells[1].innerText.trim())),['$44,820','Not calculable','Not calculable']);
   await p.goto(publicPath(prop));const city=p.locator('#hospital-brief-nyc-address-candidates');await city.waitFor({timeout:45000});
   const x=city.getByRole('row').filter({hasText:'3182231/3067720004 · Energy, water and reported hospital resources (rows)'});
   assert.equal(await x.locator('td').nth(1).innerText(),'2');
   if(width===390||width===1440){
    await x.locator('a').click();await p.getByText('Energy, water and reported hospital resources',{exact:false}).first().waitFor();await p.goBack();await city.waitFor();
   }
   assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);
   if(width===390){
    const jpeg=(await p.screenshot({type:'jpeg',quality:40,clip:{x:0,y:0,width,height:580}})).toString('base64');for(let i=0;i<jpeg.length;i+=1400)console.log('PX '+jpeg.slice(i,i+1400)+' END');
   }
   console.log('WIDTH '+width);
  }finally{await c.close()}
 }
 console.log('VERIFIED correction direct return/back/forward/reload + maintenance + property, with original hosted live assets checked');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
