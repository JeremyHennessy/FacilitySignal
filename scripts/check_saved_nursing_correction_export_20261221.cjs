const BASE="3e7f49e2f7d0d84e78e68258462f34ae3aec2d74", pins={"product/client.css":"6ec2c98a0454dfa35c7701c5da40596e30de67ce","product/index.html":"89b105825234473c661979c482ab14cca9585984","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"66829c9c2007fcfca4d76e62a3f330686a3a5fd1"};
function transform(s){
const a='const routeFor=(date)=>nursingBriefHref(r,"facility",{...opts,nc_from:date||"",nc_to:date||""});';
const b='evidence,family,routeFor(null));\n  put("Reported correction evidence",kind+" latest reported correction date",latest,"reported correction date",dateState,reg?.manifest.release??sourcePins.nursing[1],source,sha,evidence,field,routeFor(latest));';
const c='function nursingBriefExportRows(r,rows,base){';
const d='new URL(x.href,x.section==="Reported correction evidence"?location.origin+location.pathname:base).href';
if([a,c,d].some(x=>s.split(x).length!==2)||!s.includes(b))throw Error("unexpected correction export baseline");
return s.replace(c,`function nursingBriefExportRows(r,rows,base){
 const portableCorrectionUrl=x=>{
  const u=new URL(x.href,location.origin+location.pathname),i=u.hash.indexOf("?"),p=new URLSearchParams(u.hash.slice(i+1));
  const back=p.get("return");
  // A saved-origin return works in its browser only. Do not export the other saved members.
  if(back?.startsWith("#compare?")&&new URLSearchParams(back.slice("#compare?".length)).has("records")){
   p.set("return",nursingBriefHref(r,"facility-brief"));
   u.hash=u.hash.slice(0,i+1)+p.toString();
  }
  return u.href
 };`).replace(d,'x.section==="Reported correction evidence"?portableCorrectionUrl(x):new URL(x.href,base).href');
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
 async function session(width,edited,seed=false){
 const c=await browser.newContext({viewport:{width,height:900},acceptDownloads:true}),p=await c.newPage(),errors=[];
 if(seed)await c.addInitScript(()=>{
  const key="facilitysignal.public.portfolio.v1";
  if(!localStorage.getItem(key))localStorage.setItem(key,JSON.stringify([
   {source:"nursing",state:"NY",ccn:"335148",name:"NY test saved label",release:"2026-10-28"},
   {source:"nursing",state:"AZ",ccn:"035070",name:"AZ test saved label",release:"2026-10-28"}
  ]));
 });
 p.on('pageerror',e=>errors.push(e.message));
 await c.route(origin+'**',async r=>{
  let n=new URL(r.request().url()).pathname.slice('/FacilitySignal/'.length);if(n==='product/')n=html;
  const local=edited&&n===js?changed:edited&&n===html?newHTML:baseline[n];
  const a=local?{status:200,body:local}:n.startsWith('web/')?await get(live+n):{status:404,body:''};
  return r.fulfill({status:a.status,body:a.body,contentType:n.endsWith('.js')?'text/javascript':n.endsWith('.css')?'text/css':n.endsWith('.json')?'application/json':'text/html'});
 });
 return {c,p,errors};
 }

 const savedRoute='#compare?'+new URLSearchParams({records:'nursing:NY:335148|nursing:AZ:035070',briefs:1,portfolio_source:'nursing'});
 async function openSaved(p){await p.goto(publicPath(savedRoute));await nursingRow(p).waitFor({timeout:45000});}
 async function exportedCorrection(p){
  const dl=p.waitForEvent('download');
  await p.getByRole('button',{name:'Download combined evidence CSV',exact:true}).click();
  let content='';for await(const b of await (await dl).createReadStream())content+=b.toString();
  const line=content.split('\n').find(x=>x.includes('335148')&&x.includes('Health latest reported correction date'));
  assert(line);const found=line.match(/http:\/\/localhost:8131\/FacilitySignal\/product\/#[^"]+/);assert(found);return {content,url:found[0].trim()};
 }
 function backFrom(url){return new URLSearchParams(new URL(url,origin).hash.split('?')[1]).get('return');}
 try{
  const base=await session(390,false,true);
  try{
   await openSaved(base.p);const e=await exportedCorrection(base.p);assert.equal(backFrom(e.url),savedRoute);
   const clean=await session(390,false);
   try{
    await clean.p.goto(e.url);
    const back=clean.p.getByRole('link',{name:'Back to research',exact:true});await back.click();
    await clean.p.getByText('Select two to four exact saved records',{exact:false}).first().waitFor();
   }finally{await clean.c.close()}
  }finally{await base.c.close()}
  console.log('BASE exact correction export reopened but returning depended on sender localStorage');
  for(const width of [360,390,768,1024,1440,1920,2560,3440]){
   const own=await session(width,true,true);
   try{
    await openSaved(own.p);
    const row=nursingRow(own.p);
    assert.equal(backFrom(await row.locator('a').getAttribute('href')),savedRoute);
    const e=await exportedCorrection(own.p);
    const fallback=backFrom(e.url);assert.match(fallback,/^#facility-brief\?/);
    assert(!e.url.includes('035070'));assert(!e.url.includes('utm_source'));
    const lines=e.content.split('\n').filter(x=>x.includes('Reported correction evidence'));
    assert.equal(lines.length,8);
    for(const line of lines){assert(line.includes('return=%23facility-brief'));assert(!line.includes('records%3D'));}
    if(width===390||width===1440){
     await row.locator('a').click();
     let dates=own.p.locator('#nursing-chronology');await dates.waitFor();
     assert.equal(await dates.locator('[name=nc_from]').inputValue(),'2026-04-22');
     await own.p.getByRole('link',{name:'Back to research',exact:true}).click();await row.waitFor();
     await own.p.goBack();await dates.waitFor();await own.p.goForward();await row.waitFor();
     await own.p.reload();await row.waitFor();
     const clean=await session(width,true);
     try{
      await clean.p.goto(e.url);dates=clean.p.locator('#nursing-chronology');await dates.waitFor();
      assert.equal(await dates.locator('[name=nc_from]').inputValue(),'2026-04-22');
      assert.equal(await clean.p.evaluate(()=>localStorage.getItem('facilitysignal.public.portfolio.v1')),null);
      await clean.p.getByRole('link',{name:'Back to research',exact:true}).click();
      await clean.p.getByRole('heading',{name:'Nursing facility evidence brief'}).waitFor();
      assert.equal((new URL(clean.p.url())).hash,fallback);assert.deepEqual(clean.errors,[]);
      await clean.p.goto(publicPath(correction));await nursingRow(clean.p).waitFor();
      assert.equal(backFrom((await exportedCorrection(clean.p)).url),correction);
     }finally{await clean.c.close()}
    }
    assert(await own.p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(own.errors,[]);
    console.log('WIDTH '+width);
   }finally{await own.c.close()}
  }
  console.log('VERIFIED saved-local return, recipient correction and provider brief, public comparison preserved');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
