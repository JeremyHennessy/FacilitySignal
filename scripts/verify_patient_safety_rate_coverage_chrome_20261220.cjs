
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="b42592e2b838f2c9fa7ebe7be1b6072bcc0580c4", pins={"product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d","product/index.html":"a18586b17740b7f0798269be62ac730941c7262d","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"d49ef133055d3994fe147b199364af586ff60b40"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const root="web/cms-hospital-remaining-structured/", manifestSha="29cc4cce39e7a4f1a10c07d00b58473cf9e208f2ba6b787f927134b3fff93c0c";
const cached=new Map(), file=(u)=>{if(!cached.has(u))cached.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cached.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}


const k="remaining-psi-precision", state="AZ", bucket=k+"-matched-"+state, fs=require("node:fs");
const hash=(p={})=>"#hospital-final-catalog?"+new URLSearchParams({kind:k,state,...p}), safe=v=>/^[\s]*[=+@-]/.test(String(v))?"'"+v:String(v);
async function get(path,pin){const v=await file(live+root+path);assert.equal(v.status,200,path);assert.equal(sha(v.body),pin);return JSON.parse(v.body)}
(async()=>{
 const assets={};for(const [p,h] of Object.entries(pins)){const f=await file(raw+p);assert.equal(f.status,200,p);assert.equal(git(f.body),h,p);assets[p]=sha(f.body)}assert.equal(assets["product/product.js"],"9142e93b398e2b0587d11edde7b1f73203c4704e3de43877585afa2687afa18c");assert.equal(assets["product/index.html"],"21f9cc95afdbba5b70b5a5f5ea6e0be1b4161c759aac8148e7097a6b4e8e6e89");
 const m=await get("manifest.json",manifestSha),src=m.sources[k],d=await get("shards/"+bucket+".json",m.shards[bucket].sha256);
 const rows=d.rows.map(([i,...r])=>[String(i),...r.map(v=>d.dictionary[v])]),psi03=rows.filter(r=>r[8]==="PSI_03");
 const unavailable=psi03.filter(r=>r[10]==="Not Available"),numeric=psi03.filter(r=>r[10]!==""&&Number.isFinite(Number(r[10])));assert.equal(unavailable.length,24);assert.equal(numeric.length,63);
 const b=await chromium.launch({...(process.env.BROWSER_EXECUTABLE?{executablePath:process.env.BROWSER_EXECUTABLE}:{}),chromiumSandbox:true});
 try{const results=[];
 for(const width of [390,768,1024,1440,1920,2560,3440]){
  const ctx=await b.newContext({viewport:{width,height:900},acceptDownloads:true});
  try{const p=await ctx.newPage(),errors=[],failed=[];p.on("pageerror",e=>errors.push(String(e)));
  await ctx.route("**/*",async r=>{const u=new URL(r.request().url()),f=u.pathname.replace(/^\/FacilitySignal\//,"").replace(/^product\/$/,"product/index.html");if(u.origin!=="http://localhost:8120"||!u.pathname.startsWith("/FacilitySignal/")||(!pins[f]&&!f.startsWith("web/"))){await r.abort();return}try{const x=await file((pins[f]?raw:live)+f);if(x.status!==200)failed.push([f,x.status]);await r.fulfill({status:x.status,body:x.body,contentType:f.endsWith(".js")?"application/javascript":f.endsWith(".css")?"text/css":f.endsWith(".json")?"application/json":"text/html"})}catch(e){failed.push([f,String(e)]);await r.abort()}});
  const measure=p.getByLabel("Exact CMS patient safety measure"),rate=p.getByLabel("Reported rate availability"),result=p.locator("#final-catalog-research-results");
  const apply=p.getByRole("button",{name:"Apply final catalog filters",exact:true}),exportAll=p.getByRole("button",{name:"Export matching final catalog source records",exact:true});
  const go=opts=>p.goto(base+"product/?utm_source=psi_test"+hash(opts));
  const download=async(action,exp)=>{const d=p.waitForEvent("download",{timeout:12000});await action.click();let csv=parse(fs.readFileSync(await(await d).path(),"utf8"));assert.deepEqual(csv.shift(),["Source edition","Dataset ID","Source SHA-256","Source ordinal",...src.fields.map(x=>x.field)]);assert.deepEqual(csv,exp.map(row=>[src.edition,src.dataset_id,src.source_sha256,...row].map(safe)));};
  await go();try{await measure.waitFor({timeout:35000})}catch(e){throw Error((await p.locator("main").innerText()).slice(0,900)+" "+JSON.stringify(failed)+" "+e)}
  await measure.selectOption("PSI_03");await rate.selectOption("nonnumeric");await apply.click();assert.equal(await result.locator("tbody tr").count(),24);
  await download(exportAll,unavailable);
  assert.equal(new URL(p.url()).hash,hash({psi_measure:"PSI_03",psi_rate:"nonnumeric"}));
  await p.reload();await measure.waitFor();assert.equal(await measure.inputValue(),"PSI_03");assert.equal(await rate.inputValue(),"nonnumeric");
  const row=unavailable[0];await p.getByRole("button",{name:"View final catalog source row "+row[0],exact:true}).click();await download(p.getByRole("button",{name:"Export this CMS source record",exact:true}),[row]);
  const detail=result.locator(".final-catalog-row-details");assert.equal(await detail.locator("tbody tr").count(),13);assert(await detail.getByText("Not Available",{exact:true}).isVisible());
  await rate.selectOption("numeric");await apply.click();await download(exportAll,numeric);
  await rate.selectOption("blank");await apply.click();assert(await exportAll.isDisabled());assert.equal(await result.locator("tbody tr").count(),0);
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  await go({psi_rate:"incorrect"});await p.getByRole("heading",{name:"Unsupported patient safety filter"}).waitFor();assert.equal(await exportAll.count(),0);
  assert.deepEqual(errors,[]);results.push({width,numeric:numeric.length,nonnumeric:unavailable.length,blank:0,fields:13,reload:true,invalidRefused:true});console.log(JSON.stringify(results.at(-1)));
  }finally{await ctx.close()}
 }
 console.log(JSON.stringify({results,chrome:b.version(),assets,edition:src.source_sha256,shard:m.shards[bucket].sha256,manifestSha}));
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
