
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="0ee012e95eee1ffebaeef4a05a974a5e3889808e", pins={"product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d","product/index.html":"94ce6de410b3291363920ff9b9f6fbbe189727f2","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"df98e78a4897a3ec6f809cc83e6cf4cd4906fedb"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const root="web/cms-hospital-catalog/", manifestSha="82edece9f03c1d5164ca1a9788799059cd4c7a16c94b196ec5303f8e521812f3";
const cached=new Map(), file=(u)=>{if(!cached.has(u))cached.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cached.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}


const kind="catalog-ipf-facility", fs=require("node:fs");
const route=(p)=>"#hospital-catalog-quality?"+new URLSearchParams({kind,...p});
async function loadData(path,pin){const f=await file(live+root+path);assert.equal(f.status,200,path);assert.equal(sha(f.body),pin,path);return JSON.parse(f.body)}
function safe(s){return /^[\s]*[=+@-]/.test(s)?"'"+s:s}
(async()=>{
 const v={};for(const [p,h] of Object.entries(pins)){const r=await file(raw+p);assert.equal(r.status,200,p);assert.equal(git(r.body),h,p);v[p]=sha(r.body)}assert.equal(v["product/product.js"],"79a2bbfd0af0022cd62266ee2d910418d48f85741f21916cdd594500afefa0bf");assert.equal(v["product/index.html"],"5dd053bd9bcc65e8fcdab7d0781c86a62eaa423d476c97e4f2d3b3c70aed208b");
 const m=await loadData("manifest.json",manifestSha),src=m.sources[kind];
 const A=kind+"-matched-AZ",U=kind+"-unmatched-AR";
 const az=await loadData("shards/"+A+".json",m.shards[A].sha256),ar=await loadData("shards/"+U+".json",m.shards[U].sha256);
 const rec=(sh,row)=>[String(row[0]),row.slice(1).map(x=>sh.dictionary[x])], ars=rec(ar,ar.rows[0]);
 const expectedAll=az.rows.map(x=>rec(az,x));
 const b=await chromium.launch({...(process.env.BROWSER_EXECUTABLE?{executablePath:process.env.BROWSER_EXECUTABLE}:{}),chromiumSandbox:true});
 try{const results=[];
 for(const width of [390,768,1024,1440,1920,2560,3440]){
  const ctx=await b.newContext({viewport:{width,height:900},acceptDownloads:true});
  try{const page=await ctx.newPage(), errors=[],failed=[];let fail=false;page.on("pageerror",e=>errors.push(String(e)));
   await ctx.route("**/*",async r=>{const u=new URL(r.request().url()),p=u.pathname.replace(/^\/FacilitySignal\//,"").replace(/^product\/$/,"product/index.html");
    if(u.origin!=="http://localhost:8120"||!u.pathname.startsWith("/FacilitySignal/")||(!pins[p]&&!p.startsWith("web/"))){await r.abort();return}
    try{if(fail&&p===root+"shards/"+A+".json"){await r.fulfill({status:503,body:"fixture unavailable"});return}const x=await file((pins[p]?raw:live)+p);if(x.status!==200)failed.push([p,x.status]); await r.fulfill({status:x.status,body:x.body,contentType:p.endsWith(".js")?"application/javascript":p.endsWith(".css")?"text/css":p.endsWith(".json")?"application/json":"text/html"});}
    catch(e){failed.push([p,String(e)]);await r.abort()}
   });
   const go=async(p,query="")=>{await page.goto(base+"product/"+query+route(p));};
   const detail=page.locator("#ipf-exact-source");const notice=page.getByText("This exact psychiatric facility record could not be verified; no other row was substituted.",{exact:true});
   const getcsv=async(name)=>{const d=page.waitForEvent("download",{timeout:12000});await page.getByRole("button",{name,exact:true}).click();return parse(fs.readFileSync(await (await d).path(),"utf8"));};
   const href=(state,row)=>route({state,record:row,source:src.source_sha256});
   function verify(csv,rows,state){const keys=csv.shift();assert.deepEqual(keys,["Source edition","Dataset ID","Source SHA-256","Source ordinal",...src.fields.map(x=>x.field),"Exact FacilitySignal evidence URL"]);assert.equal(csv.length,rows.length);
    csv.forEach((r,i)=>{const [o,v]=rows[i],u=new URL(r.at(-1));assert.equal(u.pathname,"/FacilitySignal/product/");assert.equal(u.search,"");assert.equal(u.hash,href(state,o));assert.deepEqual(r.slice(0,-1),[src.edition,src.dataset_id,src.source_sha256,o,...v].map(safe));});return csv;
   }
   await go({state:"AZ",page:2},"?utm_source=ipf_test");
   try{await page.getByText("Page 2 of 2",{exact:true}).waitFor({timeout:35000})}catch(e){throw Error((await page.locator("main").innerText()).slice(0,900)+" "+JSON.stringify(failed)+" "+e)}
   const bulk=verify(await getcsv("Export matching ASC/IPF source records"),expectedAll,"AZ");
   const o=expectedAll[25][0];await page.getByRole("button",{name:"View ASC/IPF source row "+o,exact:true}).click();
   await page.getByRole("link",{name:"Open exact psychiatric facility source record",exact:true}).click();await detail.waitFor({timeout:16000});
   assert.equal(await detail.locator("tbody tr").count(),78); verify(await getcsv("Export this ASC/IPF source record"),[expectedAll[25]],"AZ");
   assert.equal(await detail.locator('a[href^="#facility?"]').count(),1);
   await page.goBack();await page.getByText("Page 2 of 2",{exact:true}).waitFor();
   await page.goForward();await detail.waitFor();await page.reload();await detail.waitFor();
   await page.locator("body").evaluate(el=>{if(el.scrollWidth>window.innerWidth+1) throw Error("horizontal overflow")});
   await go({state:"AR",record:ars[0],source:src.source_sha256});await detail.waitFor();assert.equal(await detail.locator('a[href^="#facility?"]').count(),0);
   verify(await getcsv("Export this ASC/IPF source record"),[ars],"AR");
   await go({state:"AR",record:o,source:src.source_sha256});await notice.waitFor();assert.equal(await detail.count(),0);
   await go({state:"AZ",record:o,source:"0".repeat(64)});await notice.waitFor();assert.equal(await detail.count(),0);
   fail=true;await go({state:"AZ",record:o,source:src.source_sha256});await notice.waitFor();assert.equal(await detail.count(),0);
   assert.deepEqual(errors,[]);results.push({width,bulk:bulk.length,records:[o,ars[0]],fields:78,wrongState:true,wrongSource:true,missingShard:true,history:true});console.log(JSON.stringify(results.at(-1)));
  }finally{await ctx.close()}
 }
 console.log(JSON.stringify({results,assets:v,chrome:b.version(),source:src.source_sha256,manifest:manifestSha}));
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
