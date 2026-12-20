
const {chromium}=require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert=require('node:assert/strict'),{createHash}=require('node:crypto');
const ref="449e26f7205606674a862fa28361677a403e8013", pins={"product/client.css":"ff33e9ef7ff978d8e445a7191137f0c66f81f95d","product/index.html":"08f184226548338b32b880f341b9ed3a68f1e9b9","product/product.css":"8d928d6f977fd942e991ef088c6884f85d0d84f0","product/product.js":"a3fb27386eaeae7fd9fee99e50553992c52745b7"};
const base='http://localhost:8120/FacilitySignal/', raw='https://raw.githubusercontent.com/JeremyHennessy/FacilitySignal/'+ref+'/', live='https://jeremyhennessy.github.io/FacilitySignal/';
const sha=b=>createHash('sha256').update(b).digest('hex'), git=b=>createHash('sha1').update(Buffer.from('blob '+b.length+'\0')).update(b).digest('hex');
const root="web/cms-qcor-extension/", manifestSha="4f056c74aee5d710400dda02cff06c3350f48fa571c883431c9249439d09afe5";
const cached=new Map(), file=(u)=>{if(!cached.has(u))cached.set(u,(async()=>{const r=await fetch(u,{signal:AbortSignal.timeout(20000)});return {status:r.status,body:Buffer.from(await r.arrayBuffer())}})());return cached.get(u)};
function parse(s){let out=[],row=[],v='',inQ=false;for(let i=0;i<s.length;i++){const c=s[i];if(c==='"'){if(inQ&&s[i+1]==='"'){v+='"';i++}else inQ=!inQ}else if(!inQ&&c===','){row.push(v);v=''}else if(!inQ&&c==='\n'){row.push(v.replace(/\r$/,''));out.push(row);row=[];v=''}else if(!inQ&&c==='\r'&&s[i+1]==='\n'){}else v+=c}assert(!inQ&&row.length===0&&!v);return out}


const sid="FS-031", bucket="FS-031-00", fs=require("node:fs");
const route=p=>"#additional-regulatory?"+new URLSearchParams({sid,...p}), safe=s=>/^[\s]*[=+@-]/.test(String(s))?"'"+s:String(s);
async function fetchExact(path,sha256){let a=await file(live+path);assert.equal(a.status,200);assert.equal(sha(a.body),sha256);return JSON.parse(a.body)}
(async()=>{
 const v={};for(const [p,h] of Object.entries(pins)){const f=await file(raw+p);assert.equal(f.status,200,p);assert.equal(git(f.body),h,p);v[p]=sha(f.body)}assert.equal(v["product/product.js"],"7e59daa87845560df4dd57931c058231ea445ca4671e342a6bdeae2585a86a8e");assert.equal(v["product/index.html"],"f410a67cb2d1bd18f24fd059c8151a29c4aa93b478b6044139e0aeee8d33b5df");
 const m=await fetchExact(root+"manifest.json",manifestSha),source=m.sources[sid],pack=await fetchExact(root+"shards/"+bucket+".json",m.shards[bucket].sha256);
 function original(rows){const groups=new Map();let excluded=0;for(const [i,e,d,k] of rows){if(!e||e.length>100||e.trim()!==e||/[\x00-\x1f\x7f]/.test(e)||!/^\d{4}-\d{2}-\d{2}$/.test(d)||!Number.isFinite(Date.parse(d))||new Date(d).toISOString().slice(0,10)!==d){excluded++;continue}const key=JSON.stringify([e,d]),g=groups.get(key)||{e,d,first:i,values:[0,0,0],ordinals:[]};g.first=Math.min(g.first,i);g.values[["memo","nonmemo_tag","no_tag_reported"].indexOf(k)]++;g.ordinals.push(String(i));groups.set(key,g)}return {groups:[...groups.values()].sort((a,b)=>b.d.localeCompare(a.d)||a.first-b.first),excluded}}
 const fixtures=Object.entries(pack.records).map(([ccn,r])=>[ccn,original(r.rows),r.rows.length]).sort((a,b)=>b[1].groups.length-a[1].groups.length);
 const [ccn,expected,rawRows]=fixtures[0];assert(expected.groups.length>21);
 const refOf=g=>({ccn,event:g.e,date:g.d,edition:source.source_sha256});
 const vals=g=>[g.d,g.e,g.ordinals.length,...g.values].map(String);
 const b=await chromium.launch({...(process.env.BROWSER_EXECUTABLE?{executablePath:process.env.BROWSER_EXECUTABLE}:{}),chromiumSandbox:true});
 try{const results=[];
 for(const width of [390,768,1024,1440,1920,2560,3440]){
 const ctx=await b.newContext({viewport:{width,height:900},acceptDownloads:true});
 try{const page=await ctx.newPage(),errors=[],failed=[];let fail=false;page.on("pageerror",e=>errors.push(String(e)));
 await ctx.route("**/*",async r=>{const u=new URL(r.request().url()),p=u.pathname.replace(/^\/FacilitySignal\//,"").replace(/^product\/$/,"product/index.html");if(u.origin!=="http://localhost:8120"||!u.pathname.startsWith("/FacilitySignal/")||(!pins[p]&&!p.startsWith("web/"))){await r.abort();return}try{if(fail&&p===root+"shards/"+bucket+".json"){await r.fulfill({status:503,body:"fixture unavailable"});return}const x=await file((pins[p]?raw:live)+p);if(x.status!==200)failed.push([p,x.status]);await r.fulfill({status:x.status,body:x.body,contentType:p.endsWith(".js")?"application/javascript":p.endsWith(".css")?"text/css":p.endsWith(".json")?"application/json":"text/html"})}catch(e){failed.push([p,String(e)]);await r.abort()}});
 const goto=p=>page.goto(base+"product/?utm_source=icf_timeline_test"+route(p));
 const tl=page.locator("#icf-source-timeline"),group=page.locator("#extension-qcor-history"),table=tl.locator("tbody");
 const open=async()=>{try{await tl.locator("summary").waitFor({timeout:22000})}catch(e){throw Error((await page.locator("main").innerText()).slice(0,950)+" "+JSON.stringify(failed)+" "+e)}await tl.locator("summary").click();};
 const rendered=async(rows)=>{assert.equal(await table.locator("tr").count(),rows.length);for(let i=0;i<rows.length;i++){const tr=table.locator("tr").nth(i);assert.deepEqual(await tr.locator("td").allTextContents(),vals(rows[i]));assert.equal(await tr.locator("a").getAttribute("href"),route(refOf(rows[i])))}};
 await goto({ccn});await open();await rendered(expected.groups.slice(0,20));
 const d=page.waitForEvent("download",{timeout:12000});await tl.getByRole("button",{name:"Export ICF-IID survey timeline CSV"}).click();
 const data=parse(fs.readFileSync(await(await d).path(),"utf8"));
 assert.deepEqual(data.shift(),["Source identifier","Source SHA-256","Archive capture (UTC)","Reported survey date","Reported event ID","Source rows","Memo rows","Non-memo tag rows","No tag reported","Exact group URL"]);
 assert.equal(data.length,expected.groups.length);
 for(let i=0;i<data.length;i++){const row=data[i],g=expected.groups[i],u=new URL(row.at(-1));assert.equal(u.origin,"https://jeremyhennessy.github.io");assert.equal(u.pathname,"/FacilitySignal/product/");assert.equal(u.search,"");assert.equal(u.hash,route(refOf(g)));assert.deepEqual(row.slice(0,-1),[ccn,source.source_sha256,source.source_capture,...vals(g)].map(safe))}
 await tl.getByRole("button",{name:"Next survey groups"}).click();await rendered(expected.groups.slice(20,40));
 const selected=expected.groups[20];await table.locator("tr").first().locator("a").click();await group.getByRole("heading",{name:"Exact historical ICF-IID survey group"}).waitFor();
 await group.locator(".icf-exact-rows tbody tr").first().waitFor();assert.deepEqual(await group.locator(".icf-exact-rows tbody tr td:first-child").allTextContents(),selected.ordinals);
 await open();const curr=tl.locator('a[aria-current="true"]');assert.equal(await curr.getAttribute("href"),route(refOf(selected)));
 const next=expected.groups[21];await tl.getByRole("link",{name:"Open retained ICF-IID event "+next.e+" for "+next.d,exact:true}).click();await page.waitForFunction(o=>document.querySelector(".icf-exact-rows tbody tr td:first-child")?.textContent===o,next.ordinals[0],{timeout:10000});
 assert.deepEqual(await group.locator(".icf-exact-rows tbody tr td:first-child").allTextContents(),next.ordinals);
 await page.goBack();await page.waitForFunction(o=>document.querySelector(".icf-exact-rows tbody tr td:first-child")?.textContent===o,selected.ordinals[0],{timeout:10000});assert.deepEqual(await group.locator(".icf-exact-rows tbody tr td:first-child").allTextContents(),selected.ordinals);
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);
 await goto({...refOf(selected),edition:"0".repeat(64)});await page.getByText("No survey was selected.",{exact:true}).waitFor();assert.equal(await tl.count(),0);
 fail=true;await goto({ccn});await page.reload();await page.getByText("Verified additional QCOR records unavailable. No compliance status inferred.",{exact:true}).waitFor();assert.equal(await tl.count(),0);
 results.push({width,groups:expected.groups.length,rawRows,excluded:expected.excluded,rowsInTwoGroups:selected.ordinals.length+next.ordinals.length,history:true,wrongEdition:true,missingShard:true});console.log(JSON.stringify(results.at(-1)));
 }finally{await ctx.close()}
 }
 console.log(JSON.stringify({results,assets:v,chrome:b.version(),ccn,manifestSha,edition:source.source_sha256,shard:m.shards[bucket].sha256}));
 }finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
